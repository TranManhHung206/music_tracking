"""Wrapper tương thích ủy quyền cho canonical runner scripts/verify.py (M1-VERIFY)."""

from pathlib import Path
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[4]
CANONICAL_VERIFY = REPO_ROOT / "scripts" / "verify.py"


def main(argv: list[str] | None = None) -> int:
    """Ủy quyền thực thi sang scripts/verify.py với profile deterministic mặc định."""
    extra_args = list(sys.argv[1:] if argv is None else argv)
    if "--profile" not in extra_args:
        extra_args = ["--profile", "deterministic", *extra_args]
    proc = subprocess.run([sys.executable, str(CANONICAL_VERIFY), *extra_args], cwd=str(REPO_ROOT))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
