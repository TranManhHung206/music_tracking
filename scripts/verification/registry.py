"""Đăng ký các profile và danh sách check chuẩn cho canonical verification CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class CheckSpec:
    """Đặc tả một bước kiểm định trong hệ thống verification CLI."""

    check_id: str
    required: bool
    commands: Callable[[Path, Path], list[list[str]]]
    cwd_rel: str = "."
    timeout_seconds: float = 120.0
    expected_artifacts: tuple[str, ...] = ()
    skip_if: Callable[[Path], str | None] | None = None
    env_overrides: dict[str, str] = field(default_factory=dict)


def _npm_bin() -> str:
    """Trả về tên lệnh npm phù hợp theo hệ điều hành Windows hoặc POSIX."""
    return "npm.cmd" if os.name == "nt" else "npm"


def _npx_bin() -> str:
    """Trả về tên lệnh npx phù hợp theo hệ điều hành Windows hoặc POSIX."""
    return "npx.cmd" if os.name == "nt" else "npx"


def _ruff_skip_reason(repo_root: Path) -> str | None:
    """Kiểm tra công cụ ruff có sẵn trong môi trường ảo hoặc PATH hay không."""
    import shutil
    import sys

    py_dir = Path(sys.executable).resolve().parent
    candidates = [
        py_dir / "ruff.exe",
        py_dir / "ruff",
        repo_root / ".venv" / "Scripts" / "ruff.exe",
        repo_root / ".venv" / "bin" / "ruff",
    ]
    if any(c.exists() for c in candidates):
        return None
    if shutil.which("ruff"):
        return None
    return "ruff chưa được cài đặt trong môi trường hiện tại"


def _harness_skip_reason(repo_root: Path) -> str | None:
    """Bỏ qua kiểm thử harness cục bộ nếu thư mục .agents/ không tồn tại (clean checkout)."""
    harness_test = repo_root / ".agents" / "harness" / "test_harness.py"
    if not harness_test.exists():
        return "untracked local dev tooling absent in clean checkout"
    return None


def _ruff_cmd(repo_root: Path, python_exe: Path) -> list[list[str]]:
    """Tạo lệnh chạy ruff check ở chế độ đo lường (cho phép ghi nhận baseline)."""
    return [[str(python_exe), "-m", "ruff", "check", "--exit-zero", "backend", "scripts"]]


def build_check_catalog() -> dict[str, CheckSpec]:
    """Khởi tạo danh mục toàn bộ các check kiểm định chuẩn của MusicTrack."""
    npm = _npm_bin()
    npx = _npx_bin()
    specs = [
        CheckSpec(
            check_id="env-template-check",
            required=True,
            commands=lambda _r, py: [
                [
                    str(py),
                    "-B",
                    "-c",
                    (
                        "from pathlib import Path; "
                        "assert Path('backend/.env.example').is_file(), 'Missing backend/.env.example'; "
                        "assert Path('requirements.txt').is_file(), 'Missing requirements.txt'; "
                        "assert Path('.gitignore').is_file(), 'Missing .gitignore'"
                    ),
                ]
            ],
            timeout_seconds=30.0,
        ),
        CheckSpec(
            check_id="django-check",
            required=True,
            commands=lambda _r, py: [
                [str(py), "backend/manage.py", "check", "--settings=config.settings_test"]
            ],
            timeout_seconds=60.0,
        ),
        CheckSpec(
            check_id="django-migrations-check",
            required=True,
            commands=lambda _r, py: [
                [
                    str(py),
                    "backend/manage.py",
                    "makemigrations",
                    "--check",
                    "--dry-run",
                    "--settings=config.settings_test",
                ]
            ],
            timeout_seconds=60.0,
        ),
        CheckSpec(
            check_id="backend-tests-coverage",
            required=True,
            commands=lambda _r, py: [
                [
                    str(py),
                    "-m",
                    "coverage",
                    "run",
                    "--rcfile=pyproject.toml",
                    "backend/manage.py",
                    "test",
                    "users",
                    "tracker",
                    "analytics",
                    "ai_engine",
                    "config",
                    "--settings=config.settings_test",
                ],
                [
                    str(py),
                    "-m",
                    "coverage",
                    "json",
                    "--rcfile=pyproject.toml",
                    "-o",
                    "artifacts/coverage/backend-coverage.json",
                ],
            ],
            timeout_seconds=240.0,
            expected_artifacts=("artifacts/coverage/backend-coverage.json",),
        ),
        CheckSpec(
            check_id="frontend-lint",
            required=True,
            cwd_rel="frontend",
            commands=lambda _r, _py: [[npm, "run", "lint", "--", "--max-warnings=0"]],
            timeout_seconds=90.0,
        ),
        CheckSpec(
            check_id="frontend-typecheck",
            required=True,
            cwd_rel="frontend",
            commands=lambda _r, _py: [
                [npx, "tsc", "--noEmit", "-p", "tsconfig.app.json"],
                [npx, "tsc", "--noEmit", "-p", "tsconfig.node.json"],
                [npx, "tsc", "--noEmit", "-p", "tsconfig.tests.json"],
            ],
            timeout_seconds=90.0,
        ),
        CheckSpec(
            check_id="frontend-node-tests",
            required=True,
            cwd_rel="frontend",
            commands=lambda _r, _py: [[npm, "test"]],
            timeout_seconds=90.0,
        ),
        CheckSpec(
            check_id="frontend-vitest-coverage",
            required=True,
            cwd_rel="frontend",
            commands=lambda _r, _py: [[npm, "run", "test:coverage"]],
            timeout_seconds=120.0,
            expected_artifacts=(
                "frontend/coverage/coverage-final.json",
                "frontend/coverage/coverage-summary.json",
            ),
        ),
        CheckSpec(
            check_id="frontend-build",
            required=True,
            cwd_rel="frontend",
            commands=lambda _r, _py: [[npm, "run", "build"]],
            timeout_seconds=120.0,
        ),
        CheckSpec(
            check_id="security-static-audit",
            required=True,
            commands=lambda _r, py: [
                [str(py), "scripts/verification/security_check.py", "--json"]
            ],
            timeout_seconds=60.0,
        ),
        CheckSpec(
            check_id="format-gate",
            required=True,
            commands=lambda _r, py: [
                [str(py), "scripts/verification/format_check.py", "--mode", "transition"]
            ],
            timeout_seconds=60.0,
        ),
        CheckSpec(
            check_id="verify-tooling-tests",
            required=True,
            commands=lambda _r, py: [
                [str(py), "-m", "unittest", "scripts/verification/test_verify.py"]
            ],
            timeout_seconds=60.0,
        ),
        CheckSpec(
            check_id="ruff-baseline",
            required=False,
            commands=_ruff_cmd,
            timeout_seconds=60.0,
            skip_if=_ruff_skip_reason,
        ),
        CheckSpec(
            check_id="agent-harness-tests",
            required=False,
            commands=lambda _r, py: [[str(py), ".agents/harness/test_harness.py"]],
            timeout_seconds=60.0,
            skip_if=_harness_skip_reason,
        ),
    ]

    catalog: dict[str, CheckSpec] = {}
    for spec in specs:
        if spec.check_id in catalog:
            raise ValueError(f"Trùng check_id trong registry: {spec.check_id}")
        catalog[spec.check_id] = spec
    return catalog


PROFILE_CHECK_IDS: dict[str, list[str]] = {
    "fast": [
        "env-template-check",
        "django-check",
        "frontend-lint",
        "frontend-typecheck",
        "security-static-audit",
        "format-gate",
        "verify-tooling-tests",
    ],
    "deterministic": [
        "env-template-check",
        "django-check",
        "django-migrations-check",
        "backend-tests-coverage",
        "frontend-lint",
        "frontend-typecheck",
        "frontend-node-tests",
        "frontend-vitest-coverage",
        "frontend-build",
        "security-static-audit",
        "format-gate",
        "verify-tooling-tests",
        "ruff-baseline",
        "agent-harness-tests",
    ],
}

UNIMPLEMENTED_PROFILES: dict[str, str] = {
    "integration": "integration profile requires explicit target services (M3-ENV / M5-S5.1)",
    "ai-eval": "opt-in live eval profile requires explicit owner budget and staging credentials (M6-EVAL)",
}
