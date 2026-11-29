"""Django Test Runner cô lập mạng và kiểm tra vòng đời background thread."""

import sys
import unittest
from django.test.runner import DiscoverRunner

from config.test_network_guard import (
    consume_unexpected_attempts,
    install_network_guard,
    uninstall_network_guard,
)
from config.test_thread_guard import (
    BackgroundThreadLifecycleGuard,
    set_active_thread_guard,
)


class IsolatedTestResult(unittest.TextTestResult):
    """Mở rộng TestResult để kiểm tra vi phạm mạng và thread nền ngay sau từng test."""

    def __init__(self, *args, thread_guard: BackgroundThreadLifecycleGuard, **kwargs):
        """Khởi tạo TestResult kèm tham chiếu tới bộ giám sát thread nền."""
        super().__init__(*args, **kwargs)
        self.thread_guard = thread_guard

    def _audit_post_test(self, test) -> None:
        """Kiểm tra nỗ lực mạng trái phép, ngoại lệ thread và thread treo sau mỗi test."""
        issues: list[str] = []

        attempts = consume_unexpected_attempts()
        if attempts:
            formatted = "; ".join(f"{a['method']}->{a['host']}:{a['port']}" for a in attempts)
            issues.append(f"Phát hiện kết nối mạng ngoài dự kiến ({len(attempts)}): {formatted}")

        exceptions, unfinished = self.thread_guard.collect_failures()
        if exceptions:
            formatted_exc = "; ".join(
                f"{e['thread']}:{e['exc_type']}({e['exc_value']})" for e in exceptions
            )
            issues.append(f"Phát hiện ngoại lệ chưa bắt trong thread nền: {formatted_exc}")
        if unfinished:
            issues.append(
                f"Phát hiện thread nền chưa kết thúc sau thời gian chờ: {', '.join(unfinished)}"
            )

        if issues:
            msg = " | ".join(issues)
            try:
                raise AssertionError(msg)
            except AssertionError:
                self.addFailure(test, sys.exc_info())

    def stopTest(self, test) -> None:
        """Chạy kiểm tra hậu kiểm ngay trước khi kết thúc vòng đời một test case."""
        self._audit_post_test(test)
        super().stopTest(test)


class IsolatedDiscoverRunner(DiscoverRunner):
    """Django Test Runner kích hoạt NetworkGuard và BackgroundThreadLifecycleGuard."""

    def get_resultclass(self):
        """Trả về lớp TestResult có hậu kiểm mạng và thread nền."""
        guard = self._thread_guard

        class _BoundResult(IsolatedTestResult):
            """Lớp kết quả gắn sẵn thread_guard của phiên chạy hiện tại."""

            def __init__(self, *args, **kwargs):
                """Khởi tạo TestResult với guard đã cấu hình."""
                super().__init__(*args, thread_guard=guard, **kwargs)

        return _BoundResult

    def run_suite(self, suite, **kwargs):
        """Bao bọc quá trình chạy suite trong network guard và thread lifecycle guard."""
        self._thread_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=2.0)
        install_network_guard()
        self._thread_guard.install()
        set_active_thread_guard(self._thread_guard)
        try:
            return super().run_suite(suite, **kwargs)
        finally:
            self._thread_guard.uninstall()
            set_active_thread_guard(None)
            uninstall_network_guard()
