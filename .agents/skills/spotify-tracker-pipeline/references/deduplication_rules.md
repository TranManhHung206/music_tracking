# Deduplication Rules & Batch Sync Strategy

## 1. Bản chất Trùng lặp Dữ liệu
Spotify API endpoint `/v1/me/player/recently-played` trả về tối đa 50 bài hát vừa nghe kèm mốc thời gian `played_at` (chuỗi ISO 8601, ví dụ: `2026-10-06T15:20:30.123Z`).
Nếu Celery Beat chạy 15 phút một lần, các bài hát trong 15 phút trước sẽ bị trùng lặp trong lần fetch tiếp theo.

## 2. Quy tắc Deduplication Hai Tầng

### Tầng 1: Lọc tại Ứng dụng (Memory Deduplication)
1. Trước khi truy vấn Spotify API, lấy mốc thời gian nghe mới nhất của User trong DB:
   ```python
   last_played = ListeningHistory.objects.filter(user=user).order_by('-played_at').values_list('played_at', flat=True).first()
   ```
2. Nếu có `last_played`, truyền `after = int(last_played.timestamp() * 1000)` vào Spotify API request để Spotify chỉ trả về các bài nghe sau thời điểm này.
3. Trong tập dữ liệu trả về, lọc bỏ các bản ghi trùng `(user_id, played_at)` nếu có bài cùng timestamp trong payload.

### Tầng 2: Ràng buộc Cơ sở Dữ liệu (Database Unique Constraint)
1. Bảng `ListeningHistory` khai báo:
   ```python
   models.UniqueConstraint(fields=['user', 'played_at'], name='unique_user_track_play')
   ```
2. Khi chèn dữ liệu, sử dụng cơ chế an toàn:
   ```python
   ListeningHistory.objects.bulk_create(history_objects, ignore_conflicts=True)
   ```
   Điều này ngăn chặn triệt để lỗi `IntegrityError` và tối ưu hiệu năng ghi hàng loạt (Single SQL statement).
