"""Giám sát vòng đời và ngoại lệ của background thread trong kiểm thử Django."""

from contextlib import contextmanager
import threading
import traceback


class BackgroundThreadLifecycleGuard:
    """Theo dõi thread nền, chờ có giới hạn và thu bắt ngoại lệ chưa xử lý."""

    def __init__(self, join_timeout_seconds: float = 2.0):
        """Khởi tạo bộ giám sát với thời gian chờ đồng bộ tối đa."""
        self.join_timeout_seconds = join_timeout_seconds
        self._lock = threading.Lock()
        self._orig_excepthook = None
        self._orig_thread_start = None
        self._tracked_threads: list[threading.Thread] = []
        self._exceptions: list[dict[str, str]] = []
        self._expect_exception_depth = 0
        self._installed = False

    def install(self) -> None:
        """Cài đặt hook theo dõi khởi tạo thread và ngoại lệ thread nền."""
        if self._installed:
            return
        self._orig_excepthook = threading.excepthook
        self._orig_thread_start = threading.Thread.start
        guard = self

        def _captured_excepthook(args) -> None:
            """Ghi nhận ngoại lệ không được bắt từ thread nền."""
            with guard._lock:
                if guard._expect_exception_depth == 0:
                    tb_text = "".join(
                        traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
                    )
                    guard._exceptions.append(
                        {
                            "thread": getattr(args.thread, "name", "unknown"),
                            "exc_type": getattr(args.exc_type, "__name__", str(args.exc_type)),
                            "exc_value": str(args.exc_value),
                            "traceback": tb_text[-800:],
                        }
                    )

        def _tracked_start(thread_self, *args, **kwargs):
            """Ghi lại mọi thread được khởi chạy trong phạm vi kiểm thử."""
            with guard._lock:
                guard._tracked_threads.append(thread_self)
            return guard._orig_thread_start(thread_self, *args, **kwargs)

        threading.excepthook = _captured_excepthook
        threading.Thread.start = _tracked_start
        self._installed = True

    def uninstall(self) -> None:
        """Khôi phục nguyên trạng threading.excepthook và threading.Thread.start."""
        if not self._installed:
            return
        if self._orig_excepthook is not None:
            threading.excepthook = self._orig_excepthook
        if self._orig_thread_start is not None:
            threading.Thread.start = self._orig_thread_start
        self._installed = False

    def collect_failures(self) -> tuple[list[dict[str, str]], list[str]]:
        """Chờ có giới hạn các thread đã theo dõi, trả về ngoại lệ và thread chưa kết thúc."""
        with self._lock:
            threads = list(self._tracked_threads)
            self._tracked_threads.clear()

        unfinished: list[str] = []
        for thread in threads:
            if thread is threading.current_thread():
                continue
            if thread.is_alive():
                thread.join(timeout=self.join_timeout_seconds)
            if thread.is_alive():
                unfinished.append(thread.name)

        with self._lock:
            exceptions = list(self._exceptions)
            self._exceptions.clear()
        return exceptions, unfinished

    @contextmanager
    def expect_background_exception(self):
        """Ngữ cảnh cho phép test âm tính chủ đích tạo ngoại lệ trên thread nền."""
        with self._lock:
            self._expect_exception_depth += 1
        try:
            yield
        finally:
            with self._lock:
                self._expect_exception_depth = max(0, self._expect_exception_depth - 1)


ACTIVE_THREAD_GUARD: BackgroundThreadLifecycleGuard | None = None


def get_active_thread_guard() -> BackgroundThreadLifecycleGuard | None:
    """Trả về instance bộ giám sát thread đang hoạt động trong test runner."""
    return ACTIVE_THREAD_GUARD


def set_active_thread_guard(guard: BackgroundThreadLifecycleGuard | None) -> None:
    """Gán instance bộ giám sát thread hiện hành cho tiến trình kiểm thử."""
    global ACTIVE_THREAD_GUARD
    ACTIVE_THREAD_GUARD = guard
