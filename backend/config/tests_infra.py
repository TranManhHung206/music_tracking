"""Kiểm thử hạ tầng cô lập mạng và vòng đời background thread (M1-NET & M1-THREAD)."""

import io
import socket
import threading
import time
import unittest
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from config.test_network_guard import (
    UnexpectedOutboundNetworkError,
    consume_unexpected_attempts,
    expect_blocked_network,
    install_network_guard,
    is_network_guard_installed,
    uninstall_network_guard,
)
from config.test_thread_guard import (
    BackgroundThreadLifecycleGuard,
    get_active_thread_guard,
)
from users.views import _dispatch_initial_sync


class NetworkIsolationGuardTests(SimpleTestCase):
    """Kiểm thử rào chắn mạng fail-closed trong kiểm thử deterministic."""

    def test_outbound_socket_blocked_and_recorded_even_when_caught(self):
        """Chứng minh kết nối ngoài bị chặn và ghi nhận ngay cả khi code bắt ngoại lệ."""
        install_network_guard()
        consume_unexpected_attempts()

        caught_fallback = False
        try:
            socket.create_connection(("example.com", 443), timeout=1)
        except UnexpectedOutboundNetworkError:
            caught_fallback = True

        self.assertTrue(caught_fallback)
        attempts = consume_unexpected_attempts()
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]["host"], "example.com")

    def test_loopback_blocked_unless_explicitly_allowed(self):
        """Chứng minh kết nối 127.0.0.1 cũng bị chặn mặc định khi không có trong allowlist."""
        with expect_blocked_network():
            with self.assertRaises(UnexpectedOutboundNetworkError):
                socket.create_connection(("127.0.0.1", 6379), timeout=1)

        with patch.dict("os.environ", {"TEST_ALLOWED_HOSTS": "127.0.0.1"}):
            install_network_guard()
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                # Chỉ kiểm tra không bị NetworkGuard từ chối ở bước gọi connect_ex tới cổng đóng
                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", 59999), timeout=0.05)
            except UnexpectedOutboundNetworkError as exc:
                self.fail(f"Allowlisted loopback không nên bị NetworkGuard chặn: {exc}")
            finally:
                sock.close()
                install_network_guard()
                consume_unexpected_attempts()

    def test_expect_blocked_network_does_not_fail_negative_test(self):
        """Kiểm tra ngữ cảnh expect_blocked_network cho phép negative test kiểm chứng chặn mạng."""
        with expect_blocked_network():
            with self.assertRaises(UnexpectedOutboundNetworkError):
                socket.getaddrinfo("api.spotify.com", 443)
        self.assertEqual(consume_unexpected_attempts(), [])


class BackgroundThreadLifecycleTests(TestCase):
    """Kiểm thử giám sát ngoại lệ và đồng bộ vòng đời background thread."""

    def test_thread_guard_captures_late_exception_and_restores_hooks(self):
        """Chứng minh guard bắt được ngoại lệ trễ trên thread nền và khôi phục hook gốc."""
        orig_excepthook = threading.excepthook
        orig_start = threading.Thread.start
        local_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=1.5)
        local_guard.install()
        try:
            def _late_boom():
                """Giả lập tác vụ nền ném ngoại lệ sau khoảng trễ ngắn."""
                time.sleep(0.05)
                raise RuntimeError("background sync boom")

            t = threading.Thread(target=_late_boom, daemon=True)
            t.start()
            exceptions, unfinished = local_guard.collect_failures()
            self.assertEqual(unfinished, [])
            self.assertEqual(len(exceptions), 1)
            self.assertEqual(exceptions[0]["exc_type"], "RuntimeError")
            self.assertIn("background sync boom", exceptions[0]["exc_value"])
        finally:
            local_guard.uninstall()

        self.assertIs(threading.excepthook, orig_excepthook)
        self.assertIs(threading.Thread.start, orig_start)

    def test_thread_guard_detects_unfinished_hanging_thread(self):
        """Chứng minh guard phát hiện thread nền chưa kết thúc sau bounded wait."""
        release_event = threading.Event()
        local_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=0.1)
        local_guard.install()
        try:
            def _wait_forever():
                """Giữ thread chờ tới khi test giải phóng sự kiện."""
                release_event.wait(timeout=2.0)

            t = threading.Thread(target=_wait_forever, name="hanging-worker", daemon=True)
            t.start()
            exceptions, unfinished = local_guard.collect_failures()
            self.assertEqual(exceptions, [])
            self.assertIn("hanging-worker", unfinished)
        finally:
            release_event.set()
            local_guard.uninstall()

    def test_dispatch_initial_sync_executes_and_surfaces_failure(self):
        """Kiểm thử hành vi thật của _dispatch_initial_sync trên cả đường chạy thành công và lỗi."""
        user = User.objects.create_user(username="bg_sync_user")
        called_users = []

        def _fake_ok(target_user):
            """Ghi nhận user được truyền vào tác vụ sync nền giả lập."""
            called_users.append(target_user.id)

        with patch("tracker.services.ingestion.sync_user_recently_played_pipeline", side_effect=_fake_ok):
            thread = _dispatch_initial_sync(user)
            thread.join(timeout=2.0)

        self.assertEqual(called_users, [user.id])

        # Đường chạy lỗi: xác minh ngoại lệ từ _dispatch_initial_sync bị guard thu bắt rõ ràng
        local_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=1.5)
        active = get_active_thread_guard()
        if active is not None:
            with active.expect_background_exception():
                local_guard.install()
                try:
                    with patch(
                        "tracker.services.ingestion.sync_user_recently_played_pipeline",
                        side_effect=RuntimeError("simulated sync crash"),
                    ):
                        _dispatch_initial_sync(user)
                        exceptions, unfinished = local_guard.collect_failures()
                finally:
                    local_guard.uninstall()
            self.assertEqual(unfinished, [])
            self.assertEqual(len(exceptions), 1)
            self.assertIn("simulated sync crash", exceptions[0]["exc_value"])

    def test_runner_network_guard_active_during_suite(self):
        """Xác nhận test runner đã cài đặt NetworkGuard khi chạy với settings_test."""
        self.assertTrue(is_network_guard_installed())
        # Đảm bảo hàm gỡ/cài không làm hỏng trạng thái runner hiện tại
        uninstall_network_guard()
        install_network_guard()
        self.assertTrue(is_network_guard_installed())

    def test_post_test_audit_captures_late_outbound_attempt_during_thread_join(self):
        """Chứng minh hậu kiểm test bắt được kết nối mạng muộn xảy ra trong lúc chờ thread nền."""
        from config.test_runner import IsolatedTestResult

        local_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=1.5)
        local_result = IsolatedTestResult(
            unittest.runner._WritelnDecorator(io.StringIO()),
            descriptions=False,
            verbosity=0,
            thread_guard=local_guard,
        )
        consume_unexpected_attempts()
        local_guard.install()
        try:
            def _late_outbound():
                """Giả lập thread nền gọi mạng trái phép sau một khoảng trễ ngắn."""
                time.sleep(0.06)
                try:
                    socket.create_connection(("late-bg.example", 443), timeout=1)
                except UnexpectedOutboundNetworkError:
                    pass

            bg_thread = threading.Thread(target=_late_outbound, name="late-net-worker", daemon=True)
            bg_thread.start()
            local_result._audit_post_test(self)
        finally:
            local_guard.uninstall()
            consume_unexpected_attempts()

        self.assertEqual(len(local_result.failures), 1)
        self.assertIn("late-bg.example", local_result.failures[0][1])

    def test_final_suite_audit_catches_leftover_network_attempt(self):
        """Chứng minh hậu kiểm cuối suite phát hiện kết nối mạng tồn đọng và làm fail result."""
        from config.test_runner import IsolatedDiscoverRunner

        runner = IsolatedDiscoverRunner(verbosity=0)
        runner._thread_guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=1.0)
        suite_result = unittest.TestResult()
        consume_unexpected_attempts()
        try:
            try:
                socket.create_connection(("suite-late.example", 443), timeout=1)
            except UnexpectedOutboundNetworkError:
                pass
            runner._finalize_suite_audit(suite_result)
        finally:
            consume_unexpected_attempts()

        self.assertFalse(suite_result.wasSuccessful())
        self.assertEqual(len(suite_result.failures), 1)
        self.assertIn("suite-late.example", suite_result.failures[0][1])
