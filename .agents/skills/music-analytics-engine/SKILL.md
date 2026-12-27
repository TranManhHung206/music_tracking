---
name: music-analytics-engine
description: "Xây dựng hệ thống tính toán thống kê nghe nhạc, trích xuất dữ liệu biểu đồ Radar (Audio Features), Listening Heatmap 24x7, Bar Chart Race và tối ưu Redis Caching trong app backend/analytics."
---

# Music Analytics Engine Skill

> **Trạng thái:** `stale` — Đặc tả tham chiếu dưới đây đã lệch kiến trúc hiện hành; bắt buộc kiểm tra `backend/analytics/` và `backend/config/containment.py` trước khi áp dụng. Sẽ đồng bộ đầy đủ tại `M3` / `M6`.
> **Lưu ý thực tế:** Khi `SPOTIFY_CONTAINMENT_ENABLED` bật (mặc định — `SPC-WP01b`), cả 10 endpoint `/api/analytics/` trả HTTP 503 (`code: "SPOTIFY_CONTAINMENT"`) qua `SpotifyFeatureContainmentMixin` và 9 hàm tính toán + `get_calendar_periods` ném `SpotifyContainmentError`; `register_unclassified_artists_batch` trả `0` trước khi ghi CSV. Hệ thống dùng chu kỳ lịch cố định (`week`/`month`/`year`), versioned cache (`analytics_ver:{user_id}` trong `caching.py`, thay cho `delete_pattern`), có thêm `/api/analytics/top-albums/`, `/weekly-comparison/`, `/genres/`, `/periods/`. Endpoint `/api/analytics/bar-chart-race/` đang là legacy sẽ gỡ theo quyết định `G-D04` (`M6-LEGACY`).

Kỹ năng này hướng dẫn phân hệ tính toán và phân tích dữ liệu âm nhạc trong `backend/analytics`.

---

## Workflow Chuẩn Hóa

1. **Thiết lập Bộ lọc Thời gian (Calendar Period Filters):** Kiểm tra `backend/analytics/services/filters.py` cho bộ lọc chu kỳ cố định (`week`, `month`, `year`) theo timezone người dùng.
2. **Tối ưu ORM Aggregation & Indexes:** Áp dụng tổng hợp dữ liệu bằng Django ORM (`Count`, `Avg`, `ExtractHour`, `ExtractIsoWeekDay`, `TruncDate`), tránh N+1 queries (`references/aggregation_queries.md` còn chứa tham số cũ — kiểm tra code thật).
3. **Triển khai API Radar Audio Features:** `GET /api/analytics/radar/` (lưu ý kiểm tra domain chuẩn hóa tempo với `calculations.py` và `D08`).
4. **Triển khai API Listening Heatmap:** `GET /api/analytics/heatmap/` theo ngày/giờ/tuần/tháng/năm.
5. **Các Endpoint Thống Kê Khác & Legacy:** Duy trì `summary/`, `top-tracks/`, `top-artists/`, `top-albums/`, `weekly-comparison/`, `genres/`, `periods/`. Không phát triển thêm tính năng mới trên `bar-chart-race/` (chờ gỡ tại `M6-LEGACY` theo `G-D04`).
6. **Tích hợp Bộ nhớ đệm Versioned Cache:** Sử dụng `analytics_ver:{user_id}` trong `backend/analytics/services/caching.py` hỗ trợ cả `LocMemCache` và `RedisCache` (không dùng `cache.delete_pattern` như tài liệu cũ).
7. **Chạy kiểm tra nghiệm thu:** Ưu tiên chạy qua canonical CLI (`python scripts/verify.py --profile deterministic`) hoặc test cô lập của `analytics` (`python backend/manage.py test analytics --settings=config.settings_test`); script dưới đây thuộc skill `stale`, **chỉ mang tính bổ trợ**, không phải mandatory product acceptance gate:
   ```powershell
   python .agents/skills/music-analytics-engine/scripts/verify_analytics_engine.py
   ```
   *Yêu cầu hoàn thành:* Kiểm thử runtime đạt pass và script trả exit code = 0 (không dựa vào chuỗi chữ đơn lẻ).
