"""Rào chắn cô lập mạng cho kiểm thử deterministic (chặn kết nối ra ngoài mặc định)."""

from contextlib import contextmanager
import os
import socket
import threading
import traceback
from typing import Iterable


class UnexpectedOutboundNetworkError(RuntimeError):
    """Ngoại lệ khi mã kiểm thử cố gắng mở kết nối mạng ngoài phạm vi cho phép."""


_GUARD_LOCK = threading.Lock()
_ORIG_SOCKET_CONNECT = socket.socket.connect
_ORIG_SOCKET_CONNECT_EX = socket.socket.connect_ex
_ORIG_CREATE_CONNECTION = socket.create_connection
_ORIG_GETADDRINFO = socket.getaddrinfo

_INSTALLED = False
_ALLOWED_HOSTS: set[str] = set()
_EXPECT_BLOCK_DEPTH = 0
_UNEXPECTED_ATTEMPTS: list[dict[str, object]] = []


def _parse_allowed_hosts(extra_hosts: Iterable[str] | None = None) -> set[str]:
    """Đọc danh sách host được phép kết nối từ tham số hoặc TEST_ALLOWED_HOSTS."""
    raw = os.environ.get("TEST_ALLOWED_HOSTS", "")
    hosts = {h.strip().lower() for h in raw.split(",") if h.strip()}
    if extra_hosts:
        hosts.update(str(h).strip().lower() for h in extra_hosts if str(h).strip())
    return hosts


def _extract_host_port(address) -> tuple[str, object]:
    """Trích xuất tên host và cổng từ tham số địa chỉ socket."""
    if isinstance(address, tuple) and len(address) >= 2:
        return str(address[0]).strip().lower(), address[1]
    return str(address).strip().lower(), None


def _is_host_allowed(host: str) -> bool:
    """Kiểm tra host có nằm trong danh sách kết nối hợp lệ hay không."""
    if not host:
        return False
    return host in _ALLOWED_HOSTS


def _record_and_raise(method_name: str, host: str, port: object) -> None:
    """Ghi nhận nỗ lực kết nối trái phép (trừ negative test chủ đích) và ném ngoại lệ."""
    stack_tail = traceback.format_stack(limit=8)[-4:]
    with _GUARD_LOCK:
        expected = _EXPECT_BLOCK_DEPTH > 0
        if not expected:
            _UNEXPECTED_ATTEMPTS.append(
                {
                    "method": method_name,
                    "host": host,
                    "port": port,
                    "stack_tail": stack_tail,
                }
            )
    raise UnexpectedOutboundNetworkError(
        f"[NETWORK-GUARD] Kết nối mạng bị chặn trong kiểm thử deterministic: {method_name} -> {host}:{port}"
    )


def _guarded_connect(self, address):
    """Chặn socket.connect trừ AF_UNIX nội bộ hoặc host trong allowlist."""
    if getattr(self, "family", None) == getattr(socket, "AF_UNIX", -1):
        return _ORIG_SOCKET_CONNECT(self, address)
    host, port = _extract_host_port(address)
    if _is_host_allowed(host):
        return _ORIG_SOCKET_CONNECT(self, address)
    _record_and_raise("socket.connect", host, port)


def _guarded_connect_ex(self, address):
    """Chặn socket.connect_ex trừ AF_UNIX nội bộ hoặc host trong allowlist."""
    if getattr(self, "family", None) == getattr(socket, "AF_UNIX", -1):
        return _ORIG_SOCKET_CONNECT_EX(self, address)
    host, port = _extract_host_port(address)
    if _is_host_allowed(host):
        return _ORIG_SOCKET_CONNECT_EX(self, address)
    _record_and_raise("socket.connect_ex", host, port)


def _guarded_create_connection(address, *args, **kwargs):
    """Chặn socket.create_connection trừ host trong allowlist."""
    host, port = _extract_host_port(address)
    if _is_host_allowed(host):
        return _ORIG_CREATE_CONNECTION(address, *args, **kwargs)
    _record_and_raise("socket.create_connection", host, port)


def _guarded_getaddrinfo(host, port, *args, **kwargs):
    """Chặn phân giải DNS ra ngoài trừ host hợp lệ hoặc địa chỉ None cục bộ."""
    if host is None:
        return _ORIG_GETADDRINFO(host, port, *args, **kwargs)
    host_str = str(host).strip().lower()
    if _is_host_allowed(host_str):
        return _ORIG_GETADDRINFO(host, port, *args, **kwargs)
    _record_and_raise("socket.getaddrinfo", host_str, port)


def install_network_guard(allowed_hosts: Iterable[str] | None = None) -> None:
    """Cài đặt rào chắn mạng fail-closed lên module socket tiêu chuẩn."""
    global _INSTALLED, _ALLOWED_HOSTS
    with _GUARD_LOCK:
        _ALLOWED_HOSTS = _parse_allowed_hosts(allowed_hosts)
        if _INSTALLED:
            return
        socket.socket.connect = _guarded_connect
        socket.socket.connect_ex = _guarded_connect_ex
        socket.create_connection = _guarded_create_connection
        socket.getaddrinfo = _guarded_getaddrinfo
        _INSTALLED = True


def uninstall_network_guard() -> None:
    """Khôi phục nguyên trạng các hàm socket gốc sau khi kết thúc kiểm thử."""
    global _INSTALLED, _ALLOWED_HOSTS
    with _GUARD_LOCK:
        socket.socket.connect = _ORIG_SOCKET_CONNECT
        socket.socket.connect_ex = _ORIG_SOCKET_CONNECT_EX
        socket.create_connection = _ORIG_CREATE_CONNECTION
        socket.getaddrinfo = _ORIG_GETADDRINFO
        _ALLOWED_HOSTS = set()
        _INSTALLED = False


def is_network_guard_installed() -> bool:
    """Kiểm tra trạng thái đang bật của rào chắn mạng."""
    return _INSTALLED


def consume_unexpected_attempts() -> list[dict[str, object]]:
    """Lấy và xóa danh sách các nỗ lực kết nối mạng ngoài dự kiến vừa ghi nhận."""
    with _GUARD_LOCK:
        items = list(_UNEXPECTED_ATTEMPTS)
        _UNEXPECTED_ATTEMPTS.clear()
        return items


@contextmanager
def expect_blocked_network():
    """Ngữ cảnh đánh dấu test âm tính chủ đích thử nghiệm chặn mạng."""
    global _EXPECT_BLOCK_DEPTH
    with _GUARD_LOCK:
        _EXPECT_BLOCK_DEPTH += 1
    try:
        yield
    finally:
        with _GUARD_LOCK:
            _EXPECT_BLOCK_DEPTH = max(0, _EXPECT_BLOCK_DEPTH - 1)
