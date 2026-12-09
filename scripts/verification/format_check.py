"""Kiểm tra định dạng G-D05: docstring Python <= 80 từ, comment tokenize và emoji Unicode."""

from __future__ import annotations

import argparse
import ast
import hashlib
import inspect
import io
import json
import os
import re
import sys
import tokenize
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_BASELINE_PATH = Path(__file__).resolve().with_name("format_baseline.json")

# Dải Unicode emoji chuẩn (pictographs, cờ, dingbats, kỹ thuật, keycap, ZWJ emoji)
# Không chặn tiếng Việt có dấu (Latin Extended) hay ký hiệu kỹ thuật ASCII thông thường.
EMOJI_RE = re.compile(
    r"(?:"
    r"[\U0001F300-\U0001FAFF]"
    r"|[\U0001F1E6-\U0001F1FF]{2}"
    r"|[\u2600-\u27BF]"
    r"|[\u2300-\u23FF]"
    r"|[#*0-9]\uFE0F?\u20E3"
    r")"
)

VIETNAMESE_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
)

MACHINE_COMMENT_PREFIXES = (
    "#!",
    "# -*-",
    "# coding",
    "# noqa",
    "# type: ignore",
    "# pragma:",
    "# pylint:",
)

EXCLUDED_DIRS = {
    ".venv",
    "venv",
    "node_modules",
    ".git",
    "__pycache__",
    "owner_md",
    "dist",
    "coverage",
    "htmlcov",
    "data",
    "artifacts",
    "migrations",
}

MANAGED_TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".css", ".html", ".yml", ".yaml", ".toml", ".md"}
MANAGED_ROOT_FILES = {
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
}


def discover_managed_files(repo_root: Path) -> list[Path]:
    """Liệt kê danh sách tệp nguồn do dự án quản lý trong phạm vi kiểm tra G-D05."""
    files: list[Path] = []
    for name in sorted(MANAGED_ROOT_FILES):
        cand = repo_root / name
        if cand.is_file():
            files.append(cand)

    env_example = repo_root / "backend" / ".env.example"
    if env_example.is_file():
        files.append(env_example)

    scan_roots = [
        repo_root / "backend",
        repo_root / "scripts",
        repo_root / "frontend" / "src",
        repo_root / "frontend" / "tests",
        repo_root / ".github",
        repo_root / "docs",
        repo_root / ".agents",
    ]
    for base in scan_roots:
        if not base.exists():
            continue
        for root, dirs, filenames in os.walk(base):
            dirs[:] = sorted([d for d in dirs if d not in EXCLUDED_DIRS])
            for fname in sorted(filenames):
                fpath = Path(root) / fname
                if fpath.suffix in MANAGED_TEXT_SUFFIXES or fname in {"index.html"}:
                    files.append(fpath)

    # Loại trùng giữ nguyên thứ tự ổn định
    seen: set[Path] = set()
    unique: list[Path] = []
    for p in files:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            unique.append(p)
    return unique


def count_docstring_words(docstring: str) -> int:
    """Đếm số từ trong docstring sau khi dedent và trim bằng tách khoảng trắng."""
    cleaned = inspect.cleandoc(docstring).strip()
    if not cleaned:
        return 0
    return len(cleaned.split())


def _iter_python_functions(tree: ast.AST, prefix: str = ""):
    """Duyệt toàn bộ hàm/phương thức/hàm lồng nhau theo tên đầy đủ ổn định."""
    for node in getattr(tree, "body", []):
        if isinstance(node, ast.ClassDef):
            cls_prefix = f"{prefix}.{node.name}" if prefix else node.name
            yield from _iter_python_functions(node, cls_prefix)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qualname = f"{prefix}.{node.name}" if prefix else node.name
            yield qualname, node
            yield from _iter_python_functions(node, qualname)


def _is_suspected_unaccented_text(text: str) -> bool:
    """Heuristic nhận diện văn bản có nhiều chữ cái ASCII nghi thiếu dấu tiếng Việt."""
    words = re.findall(r"[A-Za-zÀ-ỹ]+", text)
    if len(words) < 4:
        return False
    return VIETNAMESE_DIACRITIC_RE.search(text) is None


def check_python_file(fpath: Path, rel_path: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Kiểm tra docstring AST (<=80 từ) và comment tokenize trên một tệp Python."""
    violations: list[dict[str, Any]] = []
    advisories: list[dict[str, Any]] = []

    raw = fpath.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(raw, filename=rel_path)
    except SyntaxError as exc:
        violations.append(
            {
                "identity": f"{rel_path}::PY-SYNTAX::{exc.lineno or 0}",
                "path": rel_path,
                "line": exc.lineno or 0,
                "rule_id": "PY-SYNTAX",
                "symbol": f"line_{exc.lineno or 0}",
                "detail": f"Lỗi cú pháp Python: {exc.msg}",
            }
        )
        return violations, advisories

    for qualname, node in _iter_python_functions(tree):
        doc = ast.get_docstring(node, clean=False)
        if not doc or not doc.strip():
            violations.append(
                {
                    "identity": f"{rel_path}::PY-DOC-001::{qualname}",
                    "path": rel_path,
                    "line": node.lineno,
                    "rule_id": "PY-DOC-001",
                    "symbol": qualname,
                    "detail": f"Hàm/phương thức '{qualname}' thiếu docstring tiếng Việt.",
                }
            )
            continue

        wc = count_docstring_words(doc)
        if wc > 80:
            violations.append(
                {
                    "identity": f"{rel_path}::PY-DOC-002::{qualname}",
                    "path": rel_path,
                    "line": node.lineno,
                    "rule_id": "PY-DOC-002",
                    "symbol": qualname,
                    "detail": f"Docstring của '{qualname}' dài {wc} từ (giới hạn tối đa 80 từ).",
                }
            )
        elif _is_suspected_unaccented_text(inspect.cleandoc(doc)):
            advisories.append(
                {
                    "path": rel_path,
                    "line": node.lineno,
                    "rule_id": "PY-DOC-LANG-ADVISORY",
                    "symbol": qualname,
                    "detail": "Heuristic: docstring không có dấu tiếng Việt (cần rà soát thủ công).",
                }
            )

    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(raw).readline))
    except tokenize.TokenError:
        tokens = []

    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        comment_text = tok.string.strip()
        lowered = comment_text.lower()
        if any(lowered.startswith(prefix) for prefix in MACHINE_COMMENT_PREFIXES):
            continue
        body = comment_text.lstrip("#").strip()
        if not body or set(body) <= set("-=*_ "):
            continue
        if _is_suspected_unaccented_text(body):
            advisories.append(
                {
                    "path": rel_path,
                    "line": tok.start[0],
                    "rule_id": "PY-CMT-001-ADVISORY",
                    "symbol": f"comment_{tok.start[0]}",
                    "detail": "Heuristic: comment nghi thiếu dấu tiếng Việt (cần rà soát thủ công).",
                }
            )

    return violations, advisories


def check_emoji_in_file(fpath: Path, rel_path: str) -> list[dict[str, Any]]:
    """Kiểm tra emoji Unicode trong tệp văn bản mà không đánh đồng ký tự tiếng Việt."""
    violations: list[dict[str, Any]] = []
    text = fpath.read_text(encoding="utf-8", errors="replace")
    for line_no, line in enumerate(text.splitlines(), 1):
        matches = EMOJI_RE.findall(line)
        if matches:
            codepoints = ",".join(f"U+{ord(ch):04X}" for ch in matches[0])
            line_digest = hashlib.sha256(line.strip().encode("utf-8")).hexdigest()[:10]
            violations.append(
                {
                    "identity": f"{rel_path}::FMT-EMOJI-001::{line_digest}",
                    "path": rel_path,
                    "line": line_no,
                    "rule_id": "FMT-EMOJI-001",
                    "symbol": line_digest,
                    "detail": f"Phát hiện ký tự emoji ({codepoints}) vi phạm FMT-EMOJI-001.",
                }
            )
    return violations


def run_format_check(
    repo_root: Path | None = None,
    mode: str = "transition",
    baseline_path: Path | None = None,
    write_baseline: bool = False,
) -> dict[str, Any]:
    """Thực thi kiểm tra định dạng G-D05 trên toàn bộ tệp nguồn thuộc phạm vi quản lý."""
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    bpath = baseline_path or DEFAULT_BASELINE_PATH

    all_violations: list[dict[str, Any]] = []
    all_advisories: list[dict[str, Any]] = []
    scanned_files = discover_managed_files(root)

    for fpath in scanned_files:
        rel_path = fpath.relative_to(root).as_posix()
        all_violations.extend(check_emoji_in_file(fpath, rel_path))
        if fpath.suffix == ".py":
            py_violations, py_advisories = check_python_file(fpath, rel_path)
            all_violations.extend(py_violations)
            all_advisories.extend(py_advisories)

    if write_baseline:
        baseline_payload = {
            "schema_version": 1,
            "note": "Baseline nợ định dạng M1-FORMAT theo identity (không che lỗi mới).",
            "total_violations": len(all_violations),
            "violations": [
                {
                    "identity": v["identity"],
                    "path": v["path"],
                    "rule_id": v["rule_id"],
                    "symbol": v["symbol"],
                }
                for v in all_violations
            ],
        }
        bpath.write_text(json.dumps(baseline_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    baseline_ids: set[str] = set()
    if bpath.exists():
        loaded = json.loads(bpath.read_text(encoding="utf-8"))
        baseline_ids = {item["identity"] for item in loaded.get("violations", [])}

    new_violations = [v for v in all_violations if v["identity"] not in baseline_ids]
    baseline_debt = [v for v in all_violations if v["identity"] in baseline_ids]

    if mode == "strict":
        passed = len(all_violations) == 0
    else:
        passed = len(new_violations) == 0

    return {
        "passed": passed,
        "mode": mode,
        "scanned_files_count": len(scanned_files),
        "total_violations": len(all_violations),
        "baseline_debt_count": len(baseline_debt),
        "new_violations_count": len(new_violations),
        "new_violations": new_violations[:50],
        "advisory_warnings_count": len(all_advisories),
        "language_heuristic_limitation": (
            "Kiểm tra tiếng Việt có dấu chỉ là cảnh báo heuristic, không thay thế review thủ công."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Điểm vào CLI cho kiểm tra định dạng G-D05."""
    parser = argparse.ArgumentParser(description="MusicTrack G-D05 Format Verifier")
    parser.add_argument("--repo-root", type=Path, default=None, help="Đường dẫn thư mục gốc dự án")
    parser.add_argument("--mode", choices=["transition", "strict"], default="transition")
    parser.add_argument("--baseline", type=Path, default=None, help="Đường dẫn format_baseline.json")
    parser.add_argument("--write-baseline", action="store_true", help="Ghi baseline nợ định dạng hiện hành")
    parser.add_argument("--json", action="store_true", help="In kết quả dạng JSON")
    args = parser.parse_args(argv)

    result = run_format_check(
        repo_root=args.repo_root,
        mode=args.mode,
        baseline_path=args.baseline,
        write_baseline=args.write_baseline,
    )
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        status_label = "[PASSED]" if result["passed"] else "[FAILED]"
        print(
            f"{status_label} format-gate ({result['mode']}): scanned={result['scanned_files_count']}, "
            f"baseline_debt={result['baseline_debt_count']}, new_violations={result['new_violations_count']}, "
            f"advisory_warnings={result['advisory_warnings_count']}"
        )
        for v in result["new_violations"]:
            print(f"  - {v['path']}:{v['line']} [{v['rule_id']}] {v['detail']}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
