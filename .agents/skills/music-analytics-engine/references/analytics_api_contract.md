# Analytics API Contracts & OpenAPI Specifications

## 1. Tham số Truy vấn Chung (Common Query Params)
Tất cả các endpoint đều hỗ trợ bộ lọc thời gian:
- `time_range`: `7d` | `30d` | `1y` | `custom` (Mặc định: `30d`)
- `start_date`: Định dạng `YYYY-MM-DD` (bắt buộc khi `time_range=custom`)
- `end_date`: Định dạng `YYYY-MM-DD` (bắt buộc khi `time_range=custom`)

---

## 2. Endpoints Chi tiết

### 2.1. Audio Features Radar (`GET /api/analytics/radar/`)
- **Mục đích:** Phân tích vibe âm nhạc tổng thể của người dùng trong khoảng thời gian đã chọn.
- **Giá trị chuẩn hóa:** `0.0` đến `1.0`.
- **Response Format:**
```json
{
  "time_range": "30d",
  "total_tracks_analyzed": 482,
  "features": [
    { "attribute": "valence", "score": 0.68, "description": "Tích cực, vui vẻ" },
    { "attribute": "energy", "score": 0.82, "description": "Sôi động, mạnh mẽ" },
    { "attribute": "danceability", "score": 0.74, "description": "Dễ nhảy, nhịp điệu rõ" },
    { "attribute": "acousticness", "score": 0.25, "description": "Mộc mạc, ít điện tử" },
    { "attribute": "tempo_normalized", "score": 0.62, "description": "Tốc độ nhịp (BPM chuẩn hóa)" }
  ]
}
```

### 2.2. Listening Heatmap (`GET /api/analytics/heatmap/`)
- **Mục đích:** Biểu thị mật độ các lần nghe nhạc theo khung giờ và các ngày trong tuần.
- **Response Format:**
```json
{
  "time_range": "30d",
  "max_density": 45,
  "matrix": [
    { "day_of_week": 1, "day_name": "Monday", "hour": 0, "count": 2 },
    { "day_of_week": 1, "day_name": "Monday", "hour": 8, "count": 18 },
    { "day_of_week": 1, "day_name": "Monday", "hour": 21, "count": 32 }
  ]
}
```

### 2.3. Bar Chart Race Timeline (`GET /api/analytics/bar-chart-race/`)
- **Mục đích:** Mô phỏng sự rượt đuổi thứ hạng của Top 5 nghệ sĩ theo từng tháng.
- **Response Format:**
```json
{
  "metric": "artists",
  "timeline": [
    {
      "date": "2026-01",
      "rankings": [
        { "name": "Muse", "plays": 120, "cumulative_plays": 120 },
        { "name": "The Weeknd", "plays": 95, "cumulative_plays": 95 }
      ]
    }
  ]
}
```
