# Tracker Database Schema & Indexing Strategy

## 1. Cấu trúc Thực thể Quan hệ (ERD Models)

```python
from django.db import models
from django.contrib.auth.models import User

class Artist(models.Model):
    spotify_id = models.CharField(max_length=128, unique=True, db_index=True)
    name = models.CharField(max_length=255)
    genres = models.JSONField(default=list, blank=True)
    image_url = models.URLField(max_length=512, blank=True, null=True)

    def __str__(self):
        return self.name

class Album(models.Model):
    spotify_id = models.CharField(max_length=128, unique=True, db_index=True)
    name = models.CharField(max_length=255)
    release_date = models.CharField(max_length=50, blank=True)
    image_url = models.URLField(max_length=512, blank=True, null=True)
    artists = models.ManyToManyField(Artist, related_name='albums')

    def __str__(self):
        return self.name

class Track(models.Model):
    spotify_id = models.CharField(max_length=128, unique=True, db_index=True)
    name = models.CharField(max_length=255)
    duration_ms = models.IntegerField(default=0)
    album = models.ForeignKey(Album, on_delete=models.SET_NULL, null=True, related_name='tracks')
    artists = models.ManyToManyField(Artist, related_name='tracks')
    
    # Audio Features phục vụ Radar Chart & KNN
    danceability = models.FloatField(default=0.0)
    energy = models.FloatField(default=0.0)
    valence = models.FloatField(default=0.0)
    acousticness = models.FloatField(default=0.0)
    tempo = models.FloatField(default=0.0)

    def __str__(self):
        return self.name

class ListeningHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='listening_histories')
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name='play_records')
    played_at = models.DateTimeField(db_index=True)
    context_type = models.CharField(max_length=64, blank=True, null=True) # playlist, album, artist

    class Meta:
        db_table = 'tracker_listening_history'
        constraints = [
            # Chống trùng lặp tuyệt đối
            models.UniqueConstraint(fields=['user', 'played_at'], name='unique_user_track_play')
        ]
        indexes = [
            models.Index(fields=['user', 'played_at']),
            models.Index(fields=['played_at']),
        ]
        ordering = ['-played_at']
```

## 2. Chiến lược Tối ưu Indexing
- Bảng `ListeningHistory` tăng trưởng rất nhanh (1 người nghe ~30-50 bài/ngày => ~15.000 bản ghi/năm).
- Composite index `(user, played_at)` giúp các câu truy vấn lọc theo mốc thời gian (7 ngày, 30 ngày) chạy với chi phí `Index Range Scan` thay vì `Full Table Scan`.
