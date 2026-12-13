"""Django Test Runner cô lập mạng và kiểm tra vòng đời background thread."""

import sys
import unittest
from django.test.runner import DiscoverRunner

from .rag_test_isolation import RAGTestIsolation
from .test_network_guard import (
    consume_unexpected_attempts,
    install_network_guard,
    is_network_guard_installed,
    uninstall_network_guard,
)
from .test_thread_guard import (
    BackgroundThreadLifecycleGuard,
    get_active_thread_guard,
    set_active_thread_guard,
)


def _format_audit_issues(
    exceptions: list[dict[str, str]],
    unfinished: list[str],
    attempts: list[dict[str, object]],
) -> list[str]:
    """Định dạng danh sách vi phạm thread nền và kết nối mạng thành thông báo lỗi."""
    issues: list[str] = []
    if exceptions:
        formatted_exc = "; ".join(
            f"{e['thread']}:{e['exc_type']}({e['exc_value']})" for e in exceptions
        )
        issues.append(f"Phát hiện ngoại lệ chưa bắt trong thread nền: {formatted_exc}")
    if unfinished:
        issues.append(
            f"Phát hiện thread nền chưa kết thúc sau thời gian chờ: {', '.join(unfinished)}"
        )
    if attempts:
        formatted = "; ".join(f"{a['method']}->{a['host']}:{a['port']}" for a in attempts)
        issues.append(f"Phát hiện kết nối mạng ngoài dự kiến ({len(attempts)}): {formatted}")
    return issues


def _final_suite_audit_marker() -> None:
    """Điểm đánh dấu test giả phục vụ ghi nhận lỗi hậu kiểm cuối suite."""
    return None


class IsolatedTestResult(unittest.TextTestResult):
    """Mở rộng TestResult để kiểm tra vi phạm mạng và thread nền ngay sau từng test."""

    def __init__(self, *args, thread_guard: BackgroundThreadLifecycleGuard, **kwargs):
        """Khởi tạo TestResult kèm tham chiếu tới bộ giám sát thread nền."""
        super().__init__(*args, **kwargs)
        self.thread_guard = thread_guard

    def startTest(self, test) -> None:
        """Cài fixture RAG mới trước setUp và mọi constructor trong từng test."""
        super().startTest(test)
        self._rag_guard = RAGTestIsolation()
        self._rag_guard.__enter__()

    def _audit_post_test(self, test) -> None:
        """Đồng bộ thread nền trước rồi mới kiểm tra nỗ lực mạng muộn ngay sau mỗi test."""
        exceptions, unfinished = self.thread_guard.collect_failures()
        attempts = consume_unexpected_attempts()
        issues = _format_audit_issues(exceptions, unfinished, attempts)
        rag_guard = getattr(self, "_rag_guard", None)
        if rag_guard is not None and rag_guard.violations:
            issues.append("Phát hiện truy cập RAG ngoài thư mục kiểm thử tạm")
            rag_guard.violations.clear()

        if issues:
            msg = " | ".join(issues)
            try:
                raise AssertionError(msg)
            except AssertionError:
                self.addFailure(test, sys.exc_info())

    def stopTest(self, test) -> None:
        """Chạy kiểm tra hậu kiểm ngay trước khi kết thúc vòng đời một test case."""
        try:
            self._audit_post_test(test)
        finally:
            try:
                self._rag_guard.__exit__(None, None, None)
            except Exception:
                self.addError(test, sys.exc_info())
            finally:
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

    def _finalize_suite_audit(self, result) -> None:
        """Hậu kiểm cuối suite trước khi gỡ guard để không bỏ sót kết nối mạng trễ."""
        exceptions, unfinished = self._thread_guard.collect_failures()
        attempts = consume_unexpected_attempts()
        issues = _format_audit_issues(exceptions, unfinished, attempts)
        suite_rag = getattr(self, "_suite_rag_guard", None)
        if suite_rag is not None and suite_rag.violations:
            issues.append("Phát hiện truy cập RAG ngoài fixture ở cấp suite/class")
            suite_rag.violations.clear()
        if not issues:
            return
        msg = " | ".join(issues)
        try:
            raise AssertionError(msg)
        except AssertionError:
            marker = unittest.FunctionTestCase(
                _final_suite_audit_marker,
                description="final_suite_isolation_audit",
            )
            result.addFailure(marker, sys.exc_info())

    def run_suite(self, suite, **kwargs):
        """Đồng bộ thread trước RAG teardown, hậu kiểm lỗi trễ rồi khôi phục các guard."""
        previous_thread_guard = get_active_thread_guard()
        network_was_installed = is_network_guard_installed()
        self._thread_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=2.0)
        install_network_guard()
        self._thread_guard.install()
        set_active_thread_guard(self._thread_guard)
        result = None
        try:
            try:
                with RAGTestIsolation() as self._suite_rag_guard:
                    result = super().run_suite(suite, **kwargs)
                    self._finalize_suite_audit(result)
            except Exception:
                if result is None:
                    raise
                marker = unittest.FunctionTestCase(
                    _final_suite_audit_marker, description="suite_rag_teardown"
                )
                result.addError(marker, sys.exc_info())
            self._finalize_suite_audit(result)
            return result
        finally:
            self._thread_guard.uninstall()
            set_active_thread_guard(previous_thread_guard)
            if not network_was_installed:
                uninstall_network_guard()
