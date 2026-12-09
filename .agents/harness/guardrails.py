"""
Bộ guardrail thử nghiệm (`experimental / unwired`) mức unit, không tự động chặn tool call runtime.
"""
import re
import time
import hashlib
import subprocess
import sys
from typing import Dict, Any, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# =========================================================================
# Custom Exceptions
# =========================================================================
class HarnessSecurityViolation(Exception):
    """Raised when an action violates safety or permission guardrails."""
    pass

class LoopBudgetExceeded(Exception):
    """Raised when loop budget or timeout is exhausted."""
    pass

class AgentStallDetected(Exception):
    """Raised when agent is stuck repeating identical actions >= 3 times."""
    pass

class VerificationGateFailed(Exception):
    """Raised when output fails deterministic computational verification."""
    pass


# =========================================================================
# 1. Loop Budget & Timeout Guardrail
# =========================================================================
class LoopBudgetGuardrail:
    def __init__(self, max_iterations: int = 15, timeout_seconds: float = 300.0):
        """Khởi tạo bộ giới hạn vòng lặp và thời gian thực thi."""
        self.max_iterations = max_iterations
        self.timeout_seconds = timeout_seconds
        self.current_iteration = 0
        self.start_time = time.time()

    def record_step(self):
        """Ghi nhận một bước thực thi và kiểm tra vượt ngưỡng vòng lặp hoặc timeout."""
        self.current_iteration += 1
        elapsed = time.time() - self.start_time

        if self.current_iteration > self.max_iterations:
            raise LoopBudgetExceeded(
                f"[GUARDRAIL HIT] Loop budget exceeded: {self.current_iteration}/{self.max_iterations} iterations. "
                "Halting agent execution to prevent token exhaustion."
            )

        if elapsed > self.timeout_seconds:
            raise LoopBudgetExceeded(
                f"[GUARDRAIL HIT] Execution timeout exceeded: {elapsed:.1f}s > {self.timeout_seconds}s. "
                "Halting agent execution."
            )

    def get_status(self) -> Dict[str, Any]:
        """Trả về trạng thái số bước và thời gian đã sử dụng."""
        return {
            "current_iteration": self.current_iteration,
            "max_iterations": self.max_iterations,
            "elapsed_seconds": round(time.time() - self.start_time, 2),
            "timeout_seconds": self.timeout_seconds,
        }


# =========================================================================
# 2. Loop & Stall Detector
# =========================================================================
class StallDetectorGuardrail:
    def __init__(self, threshold: int = 3):
        """Khởi tạo bộ phát hiện lặp lại thao tác giống nhau liên tiếp."""
        self.threshold = threshold
        self.call_history: List[str] = []

    def record_call(self, tool_name: str, arguments: Any):
        """Ghi nhận chữ ký lời gọi công cụ và cảnh báo khi lặp vượt ngưỡng."""
        # Tạo mã băm tất định đại diện cho lời gọi hiện tại
        payload_repr = f"{tool_name}::{repr(arguments)}"
        call_hash = hashlib.sha256(payload_repr.encode("utf-8")).hexdigest()
        self.call_history.append(call_hash)

        # Kiểm tra các mã băm liên tiếp giống hệt nhau
        if len(self.call_history) >= self.threshold:
            last_hashes = self.call_history[-self.threshold:]
            if len(set(last_hashes)) == 1:
                raise AgentStallDetected(
                    f"[GUARDRAIL HIT] Stall detected: Tool '{tool_name}' was called {self.threshold} times "
                    "consecutively with identical parameters. Agent is looping. Stopping workflow for Human Intervention."
                )


# =========================================================================
# 3. Permission Control & Command Safety Guardrail
# =========================================================================
class PermissionControlGuardrail:
    # Blacklist regex patterns for destructive or dangerous commands
    DANGEROUS_COMMAND_PATTERNS = [
        r"rm\s+-rf",
        r"rmdir\s+/s\s+/q",
        r"del\s+/[fq].*C:\\",
        r"format\s+[a-zA-Z]:",
        r"git\s+push.*--force",
        r"git\s+push.*-f\b",
        r"git\s+reset\s+--hard\s+origin",
        r"git\s+clean\s+-fdx",
        r"drop\s+database",
        r"truncate\s+table",
        r":\(\)\s*{\s*:\|:&\s*};:",  # Fork bomb
    ]

    # Sensitive files that should never be overwritten blindly
    PROTECTED_FILE_PATTERNS = [
        r"(^|/|\\)\.env$",
        r"(^|/|\\)\.git/",
    ]

    @classmethod
    def validate_command(cls, command_str: str) -> bool:
        """Kiểm tra lệnh shell có khớp danh sách mẫu lệnh nguy hiểm hay không."""
        cmd_lower = command_str.strip().lower()
        for pattern in cls.DANGEROUS_COMMAND_PATTERNS:
            if re.search(pattern, cmd_lower):
                raise HarnessSecurityViolation(
                    f"[SECURITY GUARDRAIL] Dangerous command rejected: '{command_str}'. "
                    f"Matched forbidden pattern: '{pattern}'. Human approval strictly required."
                )
        return True

    @classmethod
    def validate_file_write(cls, file_path: str) -> bool:
        """Từ chối thao tác ghi trực tiếp vào tệp cấu hình bí mật hoặc thư mục .git."""
        norm_path = file_path.replace("\\", "/").lower()
        for pattern in cls.PROTECTED_FILE_PATTERNS:
            if re.search(pattern, norm_path):
                raise HarnessSecurityViolation(
                    f"[SECURITY GUARDRAIL] Write operation blocked on protected path: '{file_path}'. "
                    "Direct tampering with secrets or git internals via automated agents is prohibited."
                )
        return True


# =========================================================================
# 4. Computational Verification Gate
# =========================================================================
class VerificationGateGuardrail:
    @staticmethod
    def verify_script(script_path: str, cwd: Optional[str] = None) -> bool:
        """Chạy script kiểm tra con và yêu cầu mã thoát 0 kèm chuỗi PASSED."""
        try:
            result = subprocess.run(
                [sys.executable, script_path],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=60,
                encoding="utf-8",
                errors="replace"
            )
            stdout = result.stdout
            if result.returncode != 0 or "PASSED" not in stdout:
                raise VerificationGateFailed(
                    f"[VERIFICATION GATE FAILED] Script '{script_path}' failed with exit code {result.returncode}.\n"
                    f"Output:\n{stdout}\n{result.stderr}"
                )
            return True
        except subprocess.TimeoutExpired:
            raise VerificationGateFailed(
                f"[VERIFICATION GATE FAILED] Script '{script_path}' timed out after 60s."
            )
        except Exception as e:
            if isinstance(e, VerificationGateFailed):
                raise
            raise VerificationGateFailed(f"Verification runner error: {e}")
