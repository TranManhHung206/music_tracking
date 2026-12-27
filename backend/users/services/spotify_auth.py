"""
Spotify OAuth & Accounts Service
Quan ly luong Authorization Code Flow, hoan doi token, refresh token va goi Spotify Profile API.
"""

import base64
from datetime import timedelta
import secrets
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from config.containment import ensure_spotify_sync_allowed
from users.models import SpotifyProfile
from users.services.encryption import decrypt_token, encrypt_token

SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_ME_URL = "https://api.spotify.com/v1/me"


class SpotifyAuthError(ValueError):
    """Ngoai le khi xac thuc hoac refresh token Spotify that bai do het han/thu hoi."""

    pass


REQUIRED_SCOPES = [
    "user-read-recently-played",
]

def get_spotify_session(retries: int = 1) -> requests.Session:
    """Tạo phiên HTTP với User-Agent MusicTrack/1.0 và retry an toàn, không retry HTTP 429."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": "MusicTrack/1.0",
        "Accept": "application/json",
    })
    if retries > 0:
        retry_strategy = Retry(
            total=retries,
            connect=retries,
            read=retries,
            status=retries,
            backoff_factor=0.5,
            status_forcelist=[500, 502, 503, 504],
            allowed_methods=frozenset(["GET", "POST"]),
            raise_on_status=False,
        )
    else:
        retry_strategy = Retry(
            total=0,
            raise_on_status=False,
        )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

def get_spotify_credentials() -> tuple[str, str, str]:
    """Lay va kiem tra thong tin xac thuc Spotify App tu settings."""
    client_id = getattr(settings, 'SPOTIFY_CLIENT_ID', '')
    client_secret = getattr(settings, 'SPOTIFY_CLIENT_SECRET', '')
    redirect_uri = getattr(settings, 'SPOTIFY_REDIRECT_URI', '')
    if not client_id or not client_secret:
        raise ImproperlyConfigured("SPOTIFY_CLIENT_ID va SPOTIFY_CLIENT_SECRET bat buoc phai co.")
    return client_id, client_secret, redirect_uri

def get_auth_header(client_id: str, client_secret: str) -> dict:
    """Tao Basic Authorization header cho request Spotify Token."""
    creds = f"{client_id}:{client_secret}".encode('utf-8')
    b64_creds = base64.b64encode(creds).decode('utf-8')
    return {
        "Authorization": f"Basic {b64_creds}",
        "Content-Type": "application/x-www-form-urlencoded"
    }

def generate_spotify_auth_url(state: str = None) -> tuple[str, str]:
    """Tao Spotify Authorization URL kem ma state token chong CSRF."""
    client_id, _, redirect_uri = get_spotify_credentials()
    if not state:
        state = secrets.token_urlsafe(24)

    scope_str = " ".join(REQUIRED_SCOPES)
    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": scope_str,
        "state": state,
        "show_dialog": "true",
    }
    encoded_params = requests.compat.urlencode(params)
    auth_url = f"{SPOTIFY_AUTH_URL}?{encoded_params}"
    return auth_url, state

def exchange_code_for_tokens(code: str) -> dict:
    """Gui ma auth code de doi lay access_token va refresh_token tu Spotify."""
    client_id, client_secret, redirect_uri = get_spotify_credentials()
    headers = get_auth_header(client_id, client_secret)
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }
    session = get_spotify_session(retries=0)
    response = session.post(SPOTIFY_TOKEN_URL, data=data, headers=headers, timeout=(10, 20))
    if response.status_code != 200:
        raise ValueError(f"Spotify token exchange failed ({response.status_code})")
    return response.json()

def fetch_spotify_profile(access_token: str) -> dict:
    """Lấy thông tin hồ sơ người dùng từ Spotify API /v1/me mà không lộ nội dung lỗi."""
    headers = {"Authorization": f"Bearer {access_token}"}
    session = get_spotify_session(retries=0)
    response = session.get(SPOTIFY_ME_URL, headers=headers, timeout=(2, 3))
    if response.status_code != 200:
        raise ValueError(f"Spotify profile fetch failed ({response.status_code})")
    return response.json()

def _clear_profile_token_state(profile) -> None:
    """Xóa trạng thái token trong bộ nhớ để không giữ lại token đã bị từ chối."""
    profile.is_sync_active = False
    profile.encrypted_access_token = ""
    profile.encrypted_refresh_token = ""
    profile.token_expires_at = None

def refresh_spotify_tokens(profile) -> str:
    """Làm mới access token có kiểm tra cờ chặn và cập nhật DB có điều kiện."""
    ensure_spotify_sync_allowed("refresh_spotify_tokens")

    fresh_state = (
        SpotifyProfile.objects.filter(pk=profile.pk)
        .values("is_sync_active", "encrypted_refresh_token")
        .first()
    )
    if (
        not fresh_state
        or not fresh_state["is_sync_active"]
        or not fresh_state["encrypted_refresh_token"]
    ):
        _clear_profile_token_state(profile)
        raise SpotifyAuthError("Phiên liên kết Spotify đã bị ngắt kết nối hoặc không còn refresh token hợp lệ.")

    initial_encrypted_refresh = fresh_state["encrypted_refresh_token"]
    refresh_token = decrypt_token(initial_encrypted_refresh)
    if not refresh_token:
        _clear_profile_token_state(profile)
        raise SpotifyAuthError("Profile không có refresh token hợp lệ.")

    client_id, client_secret, _ = get_spotify_credentials()
    headers = get_auth_header(client_id, client_secret)
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    session = get_spotify_session(retries=1)
    response = session.post(SPOTIFY_TOKEN_URL, data=data, headers=headers, timeout=(10, 20))
    if response.status_code in (400, 401):
        raise SpotifyAuthError("Phiên liên kết Spotify đã hết hạn hoặc bị thu hồi. Vui lòng đăng nhập lại Spotify.")
    if response.status_code != 200:
        raise ValueError(f"Spotify refresh token failed ({response.status_code})")

    try:
        token_data = response.json()
    except Exception:
        raise SpotifyAuthError("Phản hồi làm mới token Spotify không hợp lệ.")

    new_access_token = token_data.get("access_token") if isinstance(token_data, dict) else None
    if not isinstance(new_access_token, str) or not new_access_token.strip():
        raise SpotifyAuthError("Spotify không trả về access token hợp lệ khi làm mới phiên.")

    new_refresh_token = token_data.get("refresh_token") or refresh_token
    expires_in = token_data.get("expires_in", 3600)
    now_ts = timezone.now()
    new_encrypted_access = encrypt_token(new_access_token)
    new_encrypted_refresh = encrypt_token(new_refresh_token)
    new_expires_at = now_ts + timedelta(seconds=expires_in)

    # Kiểm tra lại cờ chặn ngay trước khi ghi DB sau khi hoàn tất lời gọi mạng.
    ensure_spotify_sync_allowed("refresh_spotify_tokens")

    updated_rows = SpotifyProfile.objects.filter(
        pk=profile.pk,
        is_sync_active=True,
        encrypted_refresh_token=initial_encrypted_refresh,
    ).update(
        encrypted_access_token=new_encrypted_access,
        encrypted_refresh_token=new_encrypted_refresh,
        token_expires_at=new_expires_at,
        updated_at=now_ts,
    )

    if updated_rows == 1:
        profile.encrypted_access_token = new_encrypted_access
        profile.encrypted_refresh_token = new_encrypted_refresh
        profile.token_expires_at = new_expires_at
        profile.updated_at = now_ts
        return new_access_token

    latest = SpotifyProfile.objects.filter(pk=profile.pk).first()
    if latest is None:
        _clear_profile_token_state(profile)
        raise SpotifyAuthError("Hồ sơ Spotify không còn tồn tại.")

    # Đồng bộ instance theo trạng thái DB để không bao giờ giữ token mới bị từ chối.
    profile.is_sync_active = latest.is_sync_active
    profile.encrypted_access_token = latest.encrypted_access_token
    profile.encrypted_refresh_token = latest.encrypted_refresh_token
    profile.token_expires_at = latest.token_expires_at
    profile.updated_at = latest.updated_at

    current_access_token = latest.get_access_token()
    if latest.is_sync_active and latest.encrypted_refresh_token and current_access_token:
        return current_access_token

    raise SpotifyAuthError("Phiên liên kết Spotify đã bị ngắt kết nối trong lúc làm mới token.")

def get_valid_access_token(profile) -> str:
    """Đọc lại trạng thái DB, kiểm tra kết nối và trả về access token hợp lệ."""
    if profile.pk is not None:
        try:
            profile.refresh_from_db(
                fields=[
                    "is_sync_active",
                    "encrypted_access_token",
                    "encrypted_refresh_token",
                    "token_expires_at",
                    "updated_at",
                ]
            )
        except SpotifyProfile.DoesNotExist:
            _clear_profile_token_state(profile)
            raise SpotifyAuthError("Hồ sơ Spotify không còn tồn tại.")

    if not profile.is_sync_active:
        raise SpotifyAuthError("Phiên liên kết Spotify đã bị ngắt kết nối.")
    if profile.is_token_expired(buffer_seconds=300):
        return refresh_spotify_tokens(profile)
    access_token = profile.get_access_token()
    if not access_token:
        raise SpotifyAuthError("Profile không có access token hợp lệ.")
    return access_token
