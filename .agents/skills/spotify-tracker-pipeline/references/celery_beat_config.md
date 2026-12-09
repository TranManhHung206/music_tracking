# Celery Beat Configuration & Worker Lifecycle

## 1. Cấu hình Celery Beat Scheduler

Trong `backend/config/celery.py` hoặc `settings.py`:
```python
from celery.schedules import crontab

app.conf.beat_schedule = {
    'scrobble-active-users-every-15m': {
        'task': 'tracker.tasks.scheduled_scrobble_all_users',
        'schedule': crontab(minute='*/15'), # Chạy mỗi 15 phút
    },
}
```

## 2. Chiến lược Điều phối Worker
Để tránh nghẽn khi có nhiều User:
- Task tổng `scheduled_scrobble_all_users` chỉ làm nhiệm vụ truy vấn danh sách `user_id` có `is_sync_active=True`.
- Với mỗi user, trigger một sub-task riêng biệt `sync_user_recently_played.delay(user_id)`.
- Điều này giúp tận dụng tối đa hàng đợi Celery đa luồng và tránh trường hợp lỗi của 1 user làm dừng luồng của các user khác.

## 3. Quản lý Lỗi & Rate Limiting
- Thiết lập `default_retry_delay = 60` (giây).
- Khi gặp HTTP 429 từ Spotify, trích xuất header `Retry-After`:
  ```python
  retry_after = int(response.headers.get('Retry-After', 60))
  raise self.retry(exc=exc, countdown=retry_after)
  ```
- Giới hạn tối đa `max_retries = 3`.
