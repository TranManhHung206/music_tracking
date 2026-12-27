"""Tiện ích kiểm tra cờ chặn đồng bộ Spotify, làm giàu, phân tích, KNN, AI và RAG lúc chạy."""

from celery.schedules import crontab
from django.conf import settings

SPOTIFY_CONTAINMENT_CODE = "SPOTIFY_CONTAINMENT"
SPOTIFY_CONTAINMENT_MESSAGE = (
    "Tính năng đồng bộ và làm giàu dữ liệu từ Spotify đang tạm khóa "
    "theo chế độ giảm rủi ro hệ thống."
)
SPOTIFY_FEATURE_CONTAINMENT_MESSAGE = (
    "Tính năng này đang tạm ngưng để rà soát việc sử dụng dữ liệu Spotify."
)


class SpotifyContainmentError(Exception):
    """Ngoại lệ khi đồng bộ, làm giàu, phân tích, AI hoặc RAG bị chặn bởi cờ hệ thống."""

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


def ensure_spotify_feature_allowed() -> None:
    """Ném SpotifyContainmentError nếu cờ chặn đang bật cho phân tích, KNN, AI hoặc RAG."""
    if is_spotify_containment_enabled():
        raise SpotifyContainmentError(SPOTIFY_FEATURE_CONTAINMENT_MESSAGE)


def ensure_llm_egress_allowed() -> None:
    """Ném SpotifyContainmentError trước mọi lời gọi gửi dữ liệu tới nhà cung cấp LLM."""
    if is_spotify_containment_enabled():
        raise SpotifyContainmentError(SPOTIFY_FEATURE_CONTAINMENT_MESSAGE)


class SpotifyFeatureContainmentMixin:
    """Mixin DRF chặn endpoint bằng HTTP 503 sau khi xác thực (401) và phân quyền (403)."""

    containment_message: str = SPOTIFY_FEATURE_CONTAINMENT_MESSAGE

    def initial(self, request, *args, **kwargs):
        """Chạy xác thực, phân quyền rồi mới kiểm tra cờ chặn trước khi vào view."""
        super().initial(request, *args, **kwargs)
        if is_spotify_containment_enabled():
            raise SpotifyContainmentError(self.containment_message)

    def handle_exception(self, exc):
        """Chuyển SpotifyContainmentError thành HTTP 503 mà không import DRF ở top-level."""
        if isinstance(exc, SpotifyContainmentError):
            from rest_framework.response import Response

            return Response(
                {"error": str(exc), "code": SPOTIFY_CONTAINMENT_CODE},
                status=503,
            )
        return super().handle_exception(exc)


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
