"""Điểm vào CLI hợp nhất duy nhất cho kiểm định MusicTrack (M1-VERIFY / G-D02)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from scripts.verification.runner import run_profile, write_result_artifact  # noqa: E402
from scripts.verification.security_check import redact_secrets  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Phân tích tham số dòng lệnh, chạy profile kiểm định và xuất báo cáo chuẩn."""
    parser = argparse.ArgumentParser(description="MusicTrack Canonical Verification CLI")
    parser.add_argument(
        "--profile",
        default="deterministic",
        choices=["fast", "deterministic", "integration", "ai-eval"],
        help="Profile kiểm định cần chạy",
    )
    parser.add_argument(
        "--check",
        action="append",
        dest="checks",
        default=None,
        help="Chỉ định check ID cụ thể (có thể lặp nhiều lần)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Đường dẫn lưu file kết quả JSON có cấu trúc",
    )
    parser.add_argument("--json", action="store_true", help="In toàn bộ JSON ra stdout")
    args = parser.parse_args(argv)

    payload, exit_code = run_profile(
        profile=args.profile,
        repo_root=REPO_ROOT,
        only_checks=args.checks,
    )

    if args.output is not None:
        out_path = args.output if args.output.is_absolute() else (Path.cwd() / args.output)
        write_result_artifact(payload, out_path)

    if args.json:
        print(redact_secrets(json.dumps(payload, indent=2, ensure_ascii=False)))
    else:
        print(
            f"[VERIFY] profile={payload['profile']} status={payload['status']} "
            f"run_id={payload['run_id']} rev={payload.get('revision')} dirty={payload.get('dirty')}"
        )
        if payload.get("reason"):
            print(f"         reason: {payload['reason']}")
        for item in payload.get("checks", []):
            req_tag = "required" if item.get("required") else "optional"
            print(
                f"  - {item['id']:26s} | {item['status']:8s} | {req_tag:8s} | "
                f"exit={str(item.get('exit_code')):4s} | {item.get('duration_ms', 0):8.1f} ms | {item.get('reason', '')}"
            )
            if item.get("required") and item.get("status") != "passed":
                if item.get("diagnostic_log"):
                    print(f"      diagnostic_log: {item['diagnostic_log']}")
                if item.get("output_tail"):
                    print("      output_tail:")
                    for line in str(item["output_tail"]).splitlines():
                        print(f"        {line}")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
