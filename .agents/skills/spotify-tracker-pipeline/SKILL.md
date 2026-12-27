---
name: spotify-tracker-pipeline
description: "Xây dựng Data Pipeline thu thập lịch sử nghe nhạc Spotify (Recently Played Tracks), xử lý chống trùng lặp (Deduplication) và lên lịch Celery Beat chạy ngầm 24/7 trong app backend/tracker."
---

# Spotify Tracker Pipeline Skill

> **Trạng thái:** `stale` — Một số đặc tả/ví dụ cũ chưa bao gồm các thành phần hiện có; bắt buộc kiểm tra mã nguồn thực tế (`backend/tracker/`, `backend/config/containment.py`) trước khi áp dụng. Sẽ đồng bộ đầy đủ tại `M3`.
> **Lưu ý thực tế:** Cờ `SPOTIFY_CONTAINMENT_ENABLED` mặc định bật để khóa đồng bộ Spotify, làm giàu Deezer/iTunes, ước lượng heuristic, lịch `CELERY_BEAT_SCHEDULE` và các lệnh quản trị (`run_auto_sync`, `enrich_existing_tracks`, `sync_spotify_artist_images`). Endpoint `/v1/audio-features` đã bị gỡ vĩnh viễn. HTTP 429 có `QUOTA_EXCEEDED` ném `SpotifyQuotaExceededError` và dừng ngay không retry/sleep.

Kỹ năng này chuẩn hóa quy trình xây dựng Data Ingestion Pipeline cho ứng dụng `backend/tracker`, thu thập lịch sử bài hát người dùng nghe từ Spotify Web API, loại bỏ trùng lặp và lưu trữ vào Database.

---

## Workflow Chuẩn Hóa

1. **Kiểm tra và chuẩn hóa Data Models:** Đối chiếu các bảng `Artist`, `Album`, `Track` (bao gồm `features_synced`, `features_source`) và `ListeningHistory` (`UniqueConstraint` trên `('user', 'played_at')`).
2. **Xây dựng Ingestion Service:** Kiểm tra `backend/tracker/services/ingestion.py` kết nối `/v1/me/player/recently-played?limit=50`, truyền `after` và giới hạn retry an toàn.
3. **Triển khai Thuật toán Deduplication:** Lọc trùng lặp trong memory và `bulk_create(ignore_conflicts=True)` theo `references/deduplication_rules.md`.
4. **Cấu hình Celery Task & Auto-Sync:** Định nghĩa Celery task bất đồng bộ cho user kích hoạt `is_sync_active=True` và kiểm tra cơ chế `run_auto_sync`.
5. **Xử lý Rate Limit & Backoff:** Bắt mã lỗi HTTP `429 Too Many Requests`, trích xuất header `Retry-After` với giới hạn retry an toàn.
6. **Chạy kiểm tra nghiệm thu:** Ưu tiên chạy qua canonical CLI (`python scripts/verify.py --profile deterministic`) hoặc test cô lập của `tracker` (`python backend/manage.py test tracker --settings=config.settings_test`); script dưới đây thuộc skill `stale`, **chỉ mang tính bổ trợ**, không phải mandatory product acceptance gate (`verify_tracker_pipeline.py` kiểm tra deduplication trên danh sách giả lập, không thay thế test `ingestion.py`):
   ```powershell
   python .agents/skills/spotify-tracker-pipeline/scripts/verify_tracker_pipeline.py
   ```
   *Yêu cầu hoàn thành:* Kiểm thử runtime đạt pass và script trả exit code = 0 (không dựa vào chuỗi chữ đơn lẻ).
