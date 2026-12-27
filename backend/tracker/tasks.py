"""
Celery Tasks cho app tracker.
Quan ly tac vu cao lich su nghe nhac bat dong bo va dinh ky Celery Beat.
"""

import logging
from celery import shared_task
from django.contrib.auth.models import User
from config.containment import (
    SPOTIFY_CONTAINMENT_CODE,
    SPOTIFY_CONTAINMENT_MESSAGE,
    SpotifyContainmentError,
    is_spotify_containment_enabled,
)
from users.models import SpotifyProfile
from tracker.services.ingestion import (
    SpotifyQuotaExceededError,
    sync_user_recently_played_pipeline,
)

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sync_user_recently_played_task(self, user_id: int):
    """Tác vụ Celery đồng bộ từng người dùng, không retry khi cờ chặn bật hoặc hết quota."""
    if is_spotify_containment_enabled():
        logger.info("Bỏ qua task sync user_id=%s do cờ chặn Spotify đang bật.", user_id)
        return {
            "status": "blocked",
            "code": SPOTIFY_CONTAINMENT_CODE,
            "reason": SPOTIFY_CONTAINMENT_MESSAGE,
        }
    try:
        user = User.objects.get(id=user_id)
        result = sync_user_recently_played_pipeline(user)
        logger.info("Sync complete for user_id=%s: status=%s", user_id, result.get("status"))
        return result
    except SpotifyContainmentError as exc:
        logger.warning("Task sync user_id=%s bị chặn bởi cờ hệ thống.", user_id)
        return {
            "status": "blocked",
            "code": SPOTIFY_CONTAINMENT_CODE,
            "reason": str(exc),
        }
    except SpotifyQuotaExceededError as exc:
        logger.warning("Task sync user_id=%s dừng do hết quota Spotify.", user_id)
        return {
            "status": "quota_exceeded",
            "code": SpotifyQuotaExceededError.code,
            "reason": str(exc),
        }
    except User.DoesNotExist:
        logger.warning("User id=%s không tồn tại.", user_id)
        return {"status": "error", "message": "User not found"}
    except RuntimeError as exc:
        err_msg = str(exc)
        if err_msg.startswith("SPOTIFY_RATE_LIMIT:"):
            try:
                retry_after = int(err_msg.split(":")[1])
            except (IndexError, ValueError):
                retry_after = 60
            logger.warning("Spotify 429 Rate Limit cho user_id=%s. Backing off %ss.", user_id, retry_after)
            raise self.retry(exc=exc, countdown=retry_after)
        raise self.retry(exc=exc, countdown=60)
    except Exception as exc:
        logger.error("Lỗi sync cho user_id=%s: %s", user_id, type(exc).__name__)
        raise self.retry(exc=exc, countdown=60)

@shared_task
def scheduled_scrobble_all_users():
    """Bộ điều phối Celery Beat, không đẩy tác vụ con nào khi cờ chặn đang bật."""
    if is_spotify_containment_enabled():
        logger.info("Bỏ qua lịch đồng bộ do cờ chặn Spotify đang bật.")
        return {
            "status": "blocked",
            "code": SPOTIFY_CONTAINMENT_CODE,
            "dispatched_users_count": 0,
        }
    active_user_ids = list(
        SpotifyProfile.objects.filter(is_sync_active=True).values_list('user_id', flat=True)
    )
    logger.info("Dispatching scheduled scrobble for %s active users.", len(active_user_ids))
    for user_id in active_user_ids:
        sync_user_recently_played_task.delay(user_id)
    return {"dispatched_users_count": len(active_user_ids)}
