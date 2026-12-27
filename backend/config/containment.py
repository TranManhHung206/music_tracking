"""Tiện ích kiểm tra cờ chặn đồng bộ và làm giàu dữ liệu từ Spotify lúc chạy."""

from celery.schedules import crontab
from django.conf import settings

SPOTIFY_CONTAINMENT_CODE = "SPOTIFY_CONTAINMENT"
SPOTIFY_CONTAINMENT_MESSAGE = (
    "Tính năng đồng bộ và làm giàu dữ liệu từ Spotify đang tạm khóa "
    "theo chế độ giảm rủi ro hệ thống."
)


class SpotifyContainmentError(Exception):
    """Ngoại lệ khi thao tác đồng bộ hoặc làm giàu dữ liệu bị chặn bởi cờ hệ thống."""

    code = SPOTIFY_CONTAINMENT_CODE

    def __init__(self, message: str | None = None):
        """Khởi tạo ngoại lệ kèm thông báo tiếng Việt và mã lỗi chuẩn."""
        super().__init__(message or SPOTIFY_CONTAINMENT_MESSAGE)


def parse_spotify_containment_flag(raw_value: object) -> bool:
    """Phân tích giá trị cờ chặn theo nguyên tắc mặc định bật khi thiếu hoặc gõ sai."""
    if isinstance(raw_value, bool):
        return raw_value
    if raw_value is None:
        return True
    if isinstance(raw_value, str):
        return raw_value.strip().lower() not in ("false", "0")
    return True


def is_spotify_containment_enabled() -> bool:
    """Đọc trạng thái cờ chặn trực tiếp từ Django settings lúc chạy mà không cache."""
    if not hasattr(settings, "SPOTIFY_CONTAINMENT_ENABLED"):
        return True
    return parse_spotify_containment_flag(
        getattr(settings, "SPOTIFY_CONTAINMENT_ENABLED", True)
    )


def ensure_spotify_sync_allowed(action: str = "") -> None:
    """Ném ngoại lệ SpotifyContainmentError nếu cờ chặn đang bật."""
    if is_spotify_containment_enabled():
        if action:
            raise SpotifyContainmentError(
                f"{SPOTIFY_CONTAINMENT_MESSAGE} ({action})"
            )
        raise SpotifyContainmentError(SPOTIFY_CONTAINMENT_MESSAGE)


def build_celery_beat_schedule(containment_enabled: bool) -> dict:
    """Trả về lịch Celery Beat rỗng khi cờ chặn bật, ngược lại giữ lịch 15 phút."""
    if containment_enabled:
        return {}
    return {
        "scrobble-active-users-every-15m": {
            "task": "tracker.tasks.scheduled_scrobble_all_users",
            "schedule": crontab(minute="*/15"),
        },
    }
