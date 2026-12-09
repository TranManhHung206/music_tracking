"""
Test Suite for Agent Harness Guardrails Engine
Demonstrates and validates that all 4 code guardrails reliably intercept violations.
"""
import sys
import os
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Add parent directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from harness.guardrails import (
    LoopBudgetGuardrail,
    StallDetectorGuardrail,
    PermissionControlGuardrail,
    VerificationGateGuardrail,
    LoopBudgetExceeded,
    AgentStallDetected,
    HarnessSecurityViolation,
    VerificationGateFailed,
)
from harness.harness_middleware import AgentHarness

def test_loop_budget_guardrail():
    """Kiểm thử guardrail giới hạn số bước lặp tối đa."""
    print("[1/4] Testing Guardrail 1: Loop Budget & Timeout...")
    budget = LoopBudgetGuardrail(max_iterations=5, timeout_seconds=10.0)
    for _ in range(5):
        budget.record_step()

    try:
        budget.record_step() # 6th step -> should trigger exception
        assert False, "Failed: Loop budget did not halt on 6th iteration"
    except LoopBudgetExceeded as e:
        print(f"      [OK] Successfully intercepted runaway loop: {e}")

def test_stall_detector_guardrail():
    """Kiểm thử guardrail phát hiện gọi công cụ giống nhau liên tiếp."""
    print("[2/4] Testing Guardrail 2: Loop & Stall Detector (>= 3 Identical Calls)...")
    detector = StallDetectorGuardrail(threshold=3)
    detector.record_call("replace_file_content", {"file": "app.py", "line": 10})
    detector.record_call("replace_file_content", {"file": "app.py", "line": 10})

    try:
        detector.record_call("replace_file_content", {"file": "app.py", "line": 10}) # 3rd identical -> stall!
        assert False, "Failed: Stall detector did not detect 3 consecutive identical calls"
    except AgentStallDetected as e:
        print(f"      [OK] Successfully caught stalled agent loop: {e}")

def test_permission_control_guardrail():
    """Kiểm thử danh sách chặn lệnh nguy hiểm và bảo vệ tệp bí mật."""
    print("[3/4] Testing Guardrail 3: Permission Control & Command Blacklist...")
    perm = PermissionControlGuardrail()

    dangerous_commands = [
        "git push origin main --force",
        "git push origin main -f",
        "rm -rf /var/data",
        "rmdir /s /q C:\\backend",
        "DROP DATABASE music_tracking;",
    ]

    for cmd in dangerous_commands:
        try:
            perm.validate_command(cmd)
            assert False, f"Failed: Destructive command was not blocked: {cmd}"
        except HarnessSecurityViolation:
            pass

    # Check protected file writing
    try:
        perm.validate_file_write("backend/.env")
        assert False, "Failed: Writing to .env was not blocked"
    except HarnessSecurityViolation:
        pass

    print("      [OK] Destructive commands and secret file writes blocked successfully.")

def test_computational_verification_gate():
    """Kiểm thử cổng chạy script kiểm chứng trả mã thoát 0 hoặc ném lỗi khi thất bại."""
    print("[4/4] Testing Guardrail 4: Computational Verification Gate...")
    gate = VerificationGateGuardrail()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        pass_script = tmp_path / "pass_script.py"
        pass_script.write_text('import sys\nprint("PASSED")\nsys.exit(0)\n', encoding="utf-8")
        fail_script = tmp_path / "fail_script.py"
        fail_script.write_text('import sys\nprint("PASSED")\nsys.exit(1)\n', encoding="utf-8")

        passed = gate.verify_script(str(pass_script))
        assert passed is True, "Verification gate failed on valid synthetic script"
        try:
            gate.verify_script(str(fail_script))
            assert False, "Verification gate did not reject failing synthetic script"
        except VerificationGateFailed:
            pass
    print("      [OK] Verification gate validated synthetic pass/fail script fixtures.")

def main():
    """Chạy toàn bộ 4 bài kiểm thử của bộ harness thử nghiệm."""
    try:
        print("=== Running Harness Guardrails Verification Suite ===")
        test_loop_budget_guardrail()
        test_stall_detector_guardrail()
        test_permission_control_guardrail()
        test_computational_verification_gate()
        print("\n[HARNESS VERIFICATION] ALL 4 CODE GUARDRAILS TESTED AND ACTIVE")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n[HARNESS FAILED]: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[UNEXPECTED ERROR]: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
