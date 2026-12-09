# User & Spotify Profile Database Schema

## 1. Mô hình Dữ liệu (Django ORM)

Ứng dụng `backend/users` mở rộng `django.contrib.auth.models.User` thông qua mô hình quan hệ 1-1 `SpotifyProfile`:

```python
from django.db import models
from django.contrib.auth.models import User

class SpotifyProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='spotify_profile')
    spotify_id = models.CharField(max_length=128, unique=True, db_index=True)
    display_name = models.CharField(max_length=255, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    avatar_url = models.URLField(max_length=512, blank=True, null=True)
    country = models.CharField(max_length=10, blank=True, null=True)
    
    # Bảo mật Tokens (Lưu dạng chuỗi mã hóa)
    encrypted_access_token = models.TextField()
    encrypted_refresh_token = models.TextField()
    token_expires_at = models.DateTimeField()
    
    is_sync_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'users_spotify_profile'
        indexes = [
            models.Index(fields=['spotify_id']),
            models.Index(fields=['is_sync_active', 'token_expires_at']),
        ]

    def __str__(self):
        return f"{self.display_name or self.spotify_id} ({self.user.username})"
```

## 2. API Response Contract (`/api/users/me/`)
Tuyệt đối không bao gồm `encrypted_access_token` và `encrypted_refresh_token` trong serializer response:

```json
{
  "id": 1,
  "username": "music_fan",
  "spotify_id": "spotify_user_9921",
  "display_name": "Hung Tran",
  "email": "hung@example.com",
  "avatar_url": "https://i.scdn.co/image/ab6775700000ee85...",
  "is_sync_active": true,
  "last_synced_at": "2026-10-06T15:00:00Z"
}
```
