# High-Performance Aggregation Queries Specification

> **Trạng thái:** `stale` — Kiểm tra `backend/analytics/services/calculations.py` và `filters.py` để xem cài đặt thực tế (hiện hỗ trợ chu kỳ lịch cố định và nhóm theo múi giờ người dùng).

## 1. Truy vấn Audio Features Radar
> **Lưu ý đối chiếu (`C-05` / `REC-04`):** Trong mã nguồn hiện tại, Radar (`backend/analytics/services/calculations.py:525-526`) chuẩn hóa bằng `min(max(raw_tempo / 200.0, 0.0), 1.0)`, trong khi KNN (`backend/ai_engine/services/knn_recommender.py:18-22`) dùng `(float(tempo_bpm) - 40.0) / 180.0`. Không mặc định đây là bug hay bắt buộc phải hợp nhất; việc đánh giá yêu cầu ngữ nghĩa từng module được xử lý tại `M3-S2.6` / `M6-S7.2` (liên quan `D08`).

Tránh loop Python để tính toán trong bộ nhớ. Sử dụng Django ORM `Avg` trực tiếp xuống SQL engine:

```python
from django.db.models import Avg

def calculate_radar_features(user, start_dt, end_dt):
    features = ListeningHistory.objects.filter(
        user=user,
        played_at__range=(start_dt, end_dt)
    ).aggregate(
        avg_valence=Avg('track__valence'),
        avg_energy=Avg('track__energy'),
        avg_danceability=Avg('track__danceability'),
        avg_acousticness=Avg('track__acousticness'),
        avg_tempo=Avg('track__tempo'),
    )
    # Chuẩn hóa tempo từ dải 0-200 BPM về 0.0 - 1.0
    raw_tempo = features.get('avg_tempo') or 120.0
    normalized_tempo = min(max(raw_tempo / 200.0, 0.0), 1.0)
    
    return {
        'valence': round(features.get('avg_valence') or 0.0, 2),
        'energy': round(features.get('avg_energy') or 0.0, 2),
        'danceability': round(features.get('avg_danceability') or 0.0, 2),
        'acousticness': round(features.get('avg_acousticness') or 0.0, 2),
        'tempo_normalized': round(normalized_tempo, 2),
    }
```

## 2. Truy vấn Heatmap Matrix (7 Ngày x 24 Giờ)
Sử dụng hàm trích xuất thời gian của cơ sở dữ liệu (`ExtractIsoWeekDay`, `ExtractHour`):

```python
from django.db.models.functions import ExtractIsoWeekDay, ExtractHour
from django.db.models import Count

def calculate_listening_heatmap(user, start_dt, end_dt):
    queryset = ListeningHistory.objects.filter(
        user=user,
        played_at__range=(start_dt, end_dt)
    ).annotate(
        day_of_week=ExtractIsoWeekDay('played_at'),  # 1 (Thứ 2) đến 7 (Chủ Nhật)
        hour=ExtractHour('played_at')                # 0 đến 23
    ).values('day_of_week', 'hour').annotate(
        count=Count('id')
    ).order_by('day_of_week', 'hour')
    
    return list(queryset)
```

## 3. Bar Chart Race Cumulative Calculations `[legacy — chờ gỡ tại M6-LEGACY theo G-D04]`
Endpoint `/api/analytics/bar-chart-race/` đã bị gỡ khỏi giao diện chính và đang thuộc lộ trình loại bỏ ở `M6-LEGACY` (`G-D04`). Không phát triển tính năng mới dựa trên phần đặc tả này.
Sử dụng Python pandas hoặc Django ORM Window Function (`Sum('plays', over=Window(partition_by=['artist'], order_by=['month']))`) để tính số lượt nghe lũy kế theo từng tháng.
