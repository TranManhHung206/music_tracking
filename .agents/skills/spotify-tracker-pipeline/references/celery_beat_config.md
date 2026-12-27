# Celery Beat Configuration & Worker Lifecycle

## 1. Cấu hình Celery Beat Scheduler

Trong `backend/config/settings.py` (qua `build_celery_beat_schedule` trong `backend/config/containment.py`):
- Khi `SPOTIFY_CONTAINMENT_ENABLED` bật (mặc định): `CELERY_BEAT_SCHEDULE = {}`.
- Khi `SPOTIFY_CONTAINMENT_ENABLED` tắt tường minh (`false` hoặc `0`):
```python
{
    "scrobble-active-users-every-15m": {
        "task": "tracker.tasks.scheduled_scrobble_all_users",
        "schedule": crontab(minute="*/15"),
    },
}
```

## 2. Chiến lược Điều phối Worker
Để tránh nghẽn khi có nhiều User:
- Khi cờ chặn bật: `scheduled_scrobble_all_users` không đẩy sub-task nào; `sync_user_recently_played_task` trả `status="blocked"` và không retry.
- Khi cờ chặn tắt: task tổng `scheduled_scrobble_all_users` truy vấn `user_id` có `is_sync_active=True` và gọi `sync_user_recently_played_task.delay(user_id)`.

## 3. Quản lý Lỗi & Rate Limiting
- Thiết lập `default_retry_delay = 60` (giây), `max_retries = 3`.
- HTTP 429 có lý do `QUOTA_EXCEEDED`: ném `SpotifyQuotaExceededError`, dừng ngay không retry và không `sleep`.
- HTTP 429 thông thường: trích xuất header `Retry-After` và retry theo countdown.
