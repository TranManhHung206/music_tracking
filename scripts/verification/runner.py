"""Bộ thực thi kiểm định chuẩn hóa với schema kết quả JSON và chính sách fail-closed."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
import uuid
from typing import Any

from scripts.verification.registry import (
    CheckSpec,
    PROFILE_CHECK_IDS,
    UNIMPLEMENTED_PROFILES,
    build_check_catalog,
)
from scripts.verification.security_check import redact_secrets

SCHEMA_VERSION = 1
REQUIRED_PASS_STATUS = "passed"


def resolve_python_executable(repo_root: Path, fallback_exe: Path | None = None) -> Path:
    """Xác định trình thông dịch Python từ .venv hoặc fallback an toàn."""
    win_venv = repo_root / ".venv" / "Scripts" / "python.exe"
    posix_venv = repo_root / ".venv" / "bin" / "python"
    if win_venv.exists():
        return win_venv
    if posix_venv.exists():
        return posix_venv
    if fallback_exe is not None:
        return fallback_exe
    import sys

    return Path(sys.executable)


def _git_metadata(repo_root: Path) -> tuple[str | None, bool | None]:
    """Thu thập Git revision và trạng thái dirty mà không ném lỗi nếu thiếu .git."""
    if not (repo_root / ".git").exists():
        return None, None
    try:
        rev = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root),
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
        status = subprocess.check_output(
            ["git", "status", "--short"],
            cwd=str(repo_root),
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
        return rev, bool(status)
    except Exception:
        return None, None


def _write_diagnostic_log(
    repo_root: Path, run_id: str, check_id: str, sections: list[str]
) -> str:
    """Lưu toàn bộ nhật ký chẩn đoán đã che giấu bí mật và trả về đường dẫn tương đối."""
    safe_run = run_id or "adhoc"
    rel_path = f"artifacts/verify/logs/{safe_run}/{check_id}.log"
    abs_path = repo_root / rel_path
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    body = redact_secrets("\n".join(sections).strip() + "\n")
    abs_path.write_text(body, encoding="utf-8")
    return rel_path


def _safe_text(raw: str | bytes | None) -> str:
    """Chuẩn hóa đầu ra stdout/stderr thành chuỗi UTF-8 an toàn."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return raw


def _prepare_expected_artifacts(
    repo_root: Path, expected_artifacts: tuple[str, ...]
) -> None:
    """Tạo thư mục cha và xóa artifact cũ đúng phạm vi trước khi chạy check."""
    resolved_root = repo_root.resolve()
    for rel_artifact in expected_artifacts:
        target = (resolved_root / rel_artifact).resolve(strict=False)
        target.relative_to(resolved_root)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() or target.is_symlink():
            target.unlink()


def execute_check_spec(
    spec: CheckSpec,
    repo_root: Path,
    python_exe: Path,
    base_env: dict[str, str] | None = None,
    run_id: str = "adhoc",
) -> dict[str, Any]:
    """Thực thi một CheckSpec, ghi nhật ký chẩn đoán và trả về kết quả có cấu trúc."""
    t0 = time.monotonic()
    if spec.skip_if is not None:
        skip_reason = spec.skip_if(repo_root)
        if skip_reason:
            return {
                "id": spec.check_id,
                "required": spec.required,
                "status": "not_run" if spec.required else "skipped",
                "exit_code": None,
                "duration_ms": round((time.monotonic() - t0) * 1000, 2),
                "reason": redact_secrets(skip_reason),
            }

    cwd = (repo_root / spec.cwd_rel).resolve()
    env = dict(os.environ if base_env is None else base_env)
    env.update(spec.env_overrides)

    # Xóa sạch artifact cũ thuộc đúng check này để tránh false pass khi chạy lại
    _prepare_expected_artifacts(repo_root, spec.expected_artifacts)

    commands = spec.commands(repo_root, python_exe)
    last_exit_code = 0
    combined_tail = ""
    diagnostic_sections: list[str] = []

    for idx, cmd in enumerate(commands, start=1):
        diagnostic_sections.append(f"=== Command {idx}/{len(commands)} (cwd={cwd}) ===\n{' '.join(cmd)}")
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(cwd),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=spec.timeout_seconds,
            )
            last_exit_code = proc.returncode
            combined_output = (proc.stdout + "\n" + proc.stderr).strip()
            # Che bí mật trên toàn bộ output trước khi cắt 600 ký tự cuối
            combined_tail = redact_secrets(combined_output)[-600:]
            diagnostic_sections.append(
                f"[exit_code={proc.returncode}]\n--- STDOUT ---\n{proc.stdout}\n--- STDERR ---\n{proc.stderr}"
            )
            if proc.returncode != 0:
                diag_rel = _write_diagnostic_log(repo_root, run_id, spec.check_id, diagnostic_sections)
                return {
                    "id": spec.check_id,
                    "required": spec.required,
                    "status": "failed",
                    "exit_code": proc.returncode,
                    "duration_ms": round((time.monotonic() - t0) * 1000, 2),
                    "reason": f"Command exited with code {proc.returncode}",
                    "output_tail": combined_tail,
                    "diagnostic_log": diag_rel,
                }
        except subprocess.TimeoutExpired as exc:
            partial_out = (_safe_text(exc.stdout) + "\n" + _safe_text(exc.stderr)).strip()
            # Che bí mật trước khi cắt tail để không làm hở nửa chuỗi bí mật ở ranh giới
            partial_tail = redact_secrets(partial_out)[-600:]
            diagnostic_sections.append(
                f"[timeout after {spec.timeout_seconds}s]\n--- PARTIAL OUTPUT ---\n{partial_out}"
            )
            diag_rel = _write_diagnostic_log(repo_root, run_id, spec.check_id, diagnostic_sections)
            return {
                "id": spec.check_id,
                "required": spec.required,
                "status": "timeout",
                "exit_code": None,
                "duration_ms": round((time.monotonic() - t0) * 1000, 2),
                "reason": f"Timed out after {spec.timeout_seconds}s",
                "output_tail": partial_tail,
                "diagnostic_log": diag_rel,
            }
        except (FileNotFoundError, OSError) as exc:
            err_msg = redact_secrets(f"Execution error: {exc}")
            diagnostic_sections.append(f"[os_error]\n{err_msg}")
            diag_rel = _write_diagnostic_log(repo_root, run_id, spec.check_id, diagnostic_sections)
            return {
                "id": spec.check_id,
                "required": spec.required,
                "status": "error",
                "exit_code": None,
                "duration_ms": round((time.monotonic() - t0) * 1000, 2),
                "reason": err_msg,
                "output_tail": combined_tail,
                "diagnostic_log": diag_rel,
            }

    diag_rel = _write_diagnostic_log(repo_root, run_id, spec.check_id, diagnostic_sections)
    missing_artifacts = [
        rel
        for rel in spec.expected_artifacts
        if not (repo_root / rel).is_file() or (repo_root / rel).stat().st_size == 0
    ]
    if missing_artifacts:
        return {
            "id": spec.check_id,
            "required": spec.required,
            "status": "failed",
            "exit_code": last_exit_code,
            "duration_ms": round((time.monotonic() - t0) * 1000, 2),
            "reason": f"Missing or empty expected artifact(s): {', '.join(missing_artifacts)}",
            "output_tail": combined_tail,
            "diagnostic_log": diag_rel,
        }

    return {
        "id": spec.check_id,
        "required": spec.required,
        "status": "passed",
        "exit_code": last_exit_code,
        "duration_ms": round((time.monotonic() - t0) * 1000, 2),
        "reason": "ok",
        "output_tail": combined_tail,
        "diagnostic_log": diag_rel,
    }


def compute_aggregate_status(checks: list[dict[str, Any]], expected_ids: list[str]) -> str:
    """Tính trạng thái tổng hợp từ kết quả từng check và danh sách ID bắt buộc."""
    seen_ids: set[str] = set()
    for item in checks:
        cid = item.get("id")
        if not cid or cid in seen_ids:
            return "error"
        seen_ids.add(cid)

    if set(expected_ids) != seen_ids:
        return "failed"

    for item in checks:
        st = item.get("status")
        if item.get("required", True) and st != REQUIRED_PASS_STATUS:
            return "failed"
    return "passed"


def run_profile(
    profile: str,
    repo_root: Path,
    only_checks: list[str] | None = None,
    catalog: dict[str, CheckSpec] | None = None,
    python_exe: Path | None = None,
) -> tuple[dict[str, Any], int]:
    """Chạy toàn bộ các check trong một profile và trả về JSON cấu trúc cùng exit code."""
    run_id = str(uuid.uuid4())[:12]
    revision, dirty = _git_metadata(repo_root)
    timestamp = datetime.now(timezone.utc).isoformat()

    if profile in UNIMPLEMENTED_PROFILES:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "timestamp": timestamp,
            "revision": revision,
            "dirty": dirty,
            "profile": profile,
            "status": "not_run",
            "reason": UNIMPLEMENTED_PROFILES[profile],
            "checks": [],
        }
        return payload, 2

    if profile not in PROFILE_CHECK_IDS:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "timestamp": timestamp,
            "revision": revision,
            "dirty": dirty,
            "profile": profile,
            "status": "error",
            "reason": f"Unknown verification profile: {profile}",
            "checks": [],
        }
        return payload, 2

    active_catalog = catalog if catalog is not None else build_check_catalog()
    target_ids = list(PROFILE_CHECK_IDS[profile]) if not only_checks else list(only_checks)

    # Kiểm tra trùng hoặc check_id không tồn tại trước khi thực thi
    if len(target_ids) != len(set(target_ids)):
        payload = {
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "timestamp": timestamp,
            "revision": revision,
            "dirty": dirty,
            "profile": profile,
            "status": "error",
            "reason": "Duplicate check IDs requested.",
            "checks": [],
        }
        return payload, 2

    unknown = [cid for cid in target_ids if cid not in active_catalog]
    if unknown:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "timestamp": timestamp,
            "revision": revision,
            "dirty": dirty,
            "profile": profile,
            "status": "error",
            "reason": f"Unknown check ID(s): {', '.join(unknown)}",
            "checks": [],
        }
        return payload, 2

    resolved_py = resolve_python_executable(repo_root, python_exe)
    results = [
        execute_check_spec(
            active_catalog[cid],
            repo_root=repo_root,
            python_exe=resolved_py,
            run_id=run_id,
        )
        for cid in target_ids
    ]
    overall = compute_aggregate_status(results, target_ids)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "timestamp": timestamp,
        "revision": revision,
        "dirty": dirty,
        "profile": profile,
        "status": overall,
        "checks": results,
    }
    exit_code = 0 if overall == "passed" else 1
    return payload, exit_code


def write_result_artifact(payload: dict[str, Any], output_path: Path) -> None:
    """Ghi kết quả JSON đã che giấu bí mật ra tệp đích."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = redact_secrets(json.dumps(payload, indent=2, ensure_ascii=False))
    output_path.write_text(serialized, encoding="utf-8")
