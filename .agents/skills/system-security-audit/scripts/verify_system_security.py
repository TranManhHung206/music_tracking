"""Wrapper tương thích ủy quyền cho scripts/verification/security_check.py (M1-SEC)."""

from pathlib import Path
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[4]
CANONICAL_SECURITY = REPO_ROOT / "scripts" / "verification" / "security_check.py"


def main(argv: list[str] | None = None) -> int:
    """Ủy quyền kiểm toán bảo mật tĩnh sang scripts/verification/security_check.py."""
    extra_args = list(sys.argv[1:] if argv is None else argv)
    proc = subprocess.run([sys.executable, str(CANONICAL_SECURITY), *extra_args], cwd=str(REPO_ROOT))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
