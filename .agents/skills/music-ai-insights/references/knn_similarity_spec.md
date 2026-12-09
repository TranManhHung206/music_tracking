# K-Nearest Neighbors (KNN) Song Recommendation Specification

## 1. Kiến trúc Mô hình Đề xuất (Recommendation Engine)

Sử dụng thư viện `scikit-learn` với thuật toán `NearestNeighbors`:

```python
from sklearn.neighbors import NearestNeighbors
import numpy as np

class MusicRecommender:
    def __init__(self, n_neighbors=6):
        self.n_neighbors = n_neighbors
        self.model = NearestNeighbors(n_neighbors=n_neighbors, metric='cosine', algorithm='brute')
        self.track_ids = []
        self.vectors = None

    def fit(self, track_records):
        """
        track_records: danh sách dict gồm {'id': ..., 'vector': [d, e, v, a, t]}
        """
        self.track_ids = [t['id'] for t in track_records]
        self.vectors = np.array([t['vector'] for t in track_records])
        self.model.fit(self.vectors)

    def recommend_similar_tracks(self, seed_vector, top_k=5):
        seed_arr = np.array(seed_vector).reshape(1, -1)
        distances, indices = self.model.kneighbors(seed_arr, n_neighbors=top_k + 1)
        
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            similarity = round(float(1.0 - dist), 3)
            track_id = self.track_ids[idx]
            results.append({
                'track_id': track_id,
                'similarity_score': similarity
            })
        return results
```

## 2. Quy tắc Lọc Kết quả
1. Bỏ qua chính bài hát gốc (`seed_track`).
2. Chỉ trả về các bài hát có `similarity_score >= 0.70`.
3. Ưu tiên các bài hát có cùng `genres` hoặc cùng nghệ sĩ nếu có nhiều bài cùng điểm tương đồng.
