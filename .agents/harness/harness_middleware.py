"""Middleware điều phối 4 guardrail thử nghiệm (`experimental / unwired`) cho đến `M7-G3.4`."""
from typing import Any, Dict, Optional
import os
import sys

from .guardrails import (
    LoopBudgetGuardrail,
    StallDetectorGuardrail,
    PermissionControlGuardrail,
    VerificationGateGuardrail,
    HarnessSecurityViolation,
    LoopBudgetExceeded,
    AgentStallDetected,
    VerificationGateFailed,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

class AgentHarness:
    def __init__(self, max_iterations: int = 15, timeout_seconds: float = 300.0, stall_threshold: int = 3):
        """Khởi tạo bộ middleware thử nghiệm gồm 4 lớp bảo vệ độc lập."""
        self.budget_guard = LoopBudgetGuardrail(max_iterations=max_iterations, timeout_seconds=timeout_seconds)
        self.stall_guard = StallDetectorGuardrail(threshold=stall_threshold)
        self.permission_guard = PermissionControlGuardrail()
        self.verification_gate = VerificationGateGuardrail()

    def before_tool_call(self, tool_name: str, arguments: Dict[str, Any]):
        """Kiểm tra ngân sách vòng lặp, trạng thái lặp và quyền thao tác trước khi chạy."""
        # 1. Kiểm tra ngân sách vòng lặp
        self.budget_guard.record_step()

        # 2. Kiểm tra lặp thao tác giống nhau
        self.stall_guard.record_call(tool_name, arguments)

        # 3. Kiểm tra an toàn lệnh shell và đường dẫn tệp
        if tool_name in ["run_command", "execute_terminal", "bash", "powershell"]:
            cmd = arguments.get("CommandLine") or arguments.get("command") or ""
            self.permission_guard.validate_command(cmd)

        if tool_name in ["write_to_file", "replace_file_content", "edit_file"]:
            target_file = arguments.get("TargetFile") or arguments.get("file_path") or ""
            self.permission_guard.validate_file_write(target_file)

    def verify_completion(self, verification_script_path: str, cwd: Optional[str] = None) -> bool:
        """Chạy script kiểm chứng cuối và yêu cầu exit code 0."""
        return self.verification_gate.verify_script(verification_script_path, cwd=cwd)

    def get_metrics(self) -> Dict[str, Any]:
        """Trả về thông số thực thi hiện tại của bộ middleware."""
        return self.budget_guard.get_status()
