# Redis Caching & Invalidation Strategy

## 1. Mục Tiêu Hiệu Năng
Theo NFR-1.1, thời gian tải trang Dashboard phải đạt **< 1.5 giây**. Do dữ liệu nghe nhạc có thể lên tới hàng chục nghìn dòng, việc quét DB mỗi lần người dùng refresh trang sẽ gây nghẽn CPU. Caching Redis là giải pháp bắt buộc.

## 2. Quy ước Đặt Key (Cache Key Convention)
```text
analytics:{user_id}:{metric_name}:{time_range}:{optional_hash}
```
Ví dụ:
- `analytics:42:radar:30d`
- `analytics:42:heatmap:7d`
- `analytics:42:race:1y`
- `analytics:42:radar:custom:a8f19c3b` (Hash của start_date & end_date)

## 3. Thời Gian Sống của Cache (TTL - Time to Live)

| Time Range | TTL | Lý do |
| :--- | :--- | :--- |
| `7d` | 900 giây (15 phút) | Đồng bộ theo chu kỳ cào dữ liệu của Celery Beat |
| `30d` | 1800 giây (30 phút) | Thống kê tháng ít biến động mạnh trong vài phút |
| `1y` | 86400 giây (24 giờ) | Dữ liệu lịch sử dài hạn rất ổn định |
| `custom` (quá khứ) | 86400 giây (24 giờ) | Khoảng thời gian đã đóng, không có thêm lượt phát mới |

## 4. Cơ chế Vô hiệu hóa Cache (Cache Invalidation)
Khi task Celery `sync_user_recently_played` phát hiện và thêm mới ít nhất 1 bài hát (`created_count > 0`), gọi hàm xóa cache cục bộ:
```python
from django.core.cache import cache

def invalidate_user_analytics_cache(user_id: int):
    # Pattern match xóa các key thuộc user
    cache.delete_pattern(f"analytics:{user_id}:*")
```
