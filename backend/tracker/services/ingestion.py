"""
Ingestion & Scrobbling Service
Cung cap logic thu thap Recently Played tu Spotify API, deduplication 2 tang, va dong bo Audio Features.
"""

from datetime import datetime, timedelta, timezone as dt_timezone
import logging
import time
from django.utils import timezone
from django.db import transaction

from config.containment import SpotifyContainmentError, ensure_spotify_sync_allowed
from users.models import SpotifyProfile
from users.services.spotify_auth import (
    SpotifyAuthError,
    get_spotify_session,
    get_valid_access_token,
    refresh_spotify_tokens,
)
from tracker.models import Artist, Album, Track, ListeningHistory

logger = logging.getLogger(__name__)


class SpotifyUpstreamError(RuntimeError):
    """Ngoai le khi Spotify Web API tra ve loi he thong 5xx."""

    pass


class SpotifyQuotaExceededError(Exception):
    """Ngoại lệ khi Spotify trả HTTP 429 với lý do QUOTA_EXCEEDED, không được retry."""

    code = "SPOTIFY_QUOTA_EXCEEDED"

    def __init__(self, message: str | None = None):
        """Khởi tạo ngoại lệ hết quota kèm thông báo tiếng Việt rõ nghĩa."""
        super().__init__(
            message
            or "Ứng dụng đã chạm hạn mức gọi API Spotify (Quota Exceeded)."
        )


SPOTIFY_RECENTLY_PLAYED_URL = "https://api.spotify.com/v1/me/player/recently-played"
SPOTIFY_ARTIST_URL = "https://api.spotify.com/v1/artists"


def _is_quota_marker(value: object) -> bool:
    """Kiểm tra giá trị chuỗi có đúng mã QUOTA_EXCEEDED hay không."""
    return isinstance(value, str) and value.strip().upper() == "QUOTA_EXCEEDED"


def is_spotify_quota_exceeded(response) -> bool:
    """Nhận diện HTTP 429 hết quota mà không ném lỗi khi body không phải JSON."""
    if getattr(response, "status_code", None) != 429:
        return False
    try:
        payload = response.json()
    except Exception:
        return False
    if not isinstance(payload, dict):
        return False
    if _is_quota_marker(payload.get("reason")):
        return True
    err_obj = payload.get("error")
    if _is_quota_marker(err_obj):
        return True
    if isinstance(err_obj, dict):
        return _is_quota_marker(err_obj.get("reason")) or _is_quota_marker(err_obj.get("error"))
    return False


def _is_profile_sync_active_in_db(profile) -> bool:
    """Kiểm tra cờ is_sync_active mới nhất trong DB cho hồ sơ Spotify."""
    if not profile or profile.pk is None:
        return False
    return SpotifyProfile.objects.filter(pk=profile.pk, is_sync_active=True).exists()


def _invalidate_analytics_cache_safe(user_id: int) -> None:
    """Xóa cache thống kê của người dùng an toàn, bỏ qua lỗi cache nếu có."""
    try:
        from analytics.services.caching import invalidate_user_analytics_cache

        invalidate_user_analytics_cache(user_id)
    except Exception:
        pass


def _parse_retry_after_seconds(raw_value: object, default: int = 5) -> int:
    """Phân tích giá trị Retry-After sang số nguyên không âm an toàn."""
    try:
        return max(0, int(str(raw_value).strip()))
    except (TypeError, ValueError):
        return default

def parse_iso_datetime(iso_str: str) -> datetime:
    """Chuyen doi chuoi ISO 8601 tu Spotify ve datetime object co timezone."""
    clean_str = iso_str.replace("Z", "+00:00")
    return datetime.fromisoformat(clean_str)

def fetch_recently_played_from_api(access_token: str, after_ms: int = None, limit: int = 50, profile=None) -> dict:
    """Gọi Spotify lấy 50 bài gần nhất, tự refresh khi 401 và phân biệt lỗi hết quota."""
    ensure_spotify_sync_allowed("fetch_recently_played_from_api")
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"limit": min(limit, 50)}
    if after_ms:
        params["after"] = after_ms

    session = get_spotify_session(retries=1)
    response = session.get(SPOTIFY_RECENTLY_PLAYED_URL, headers=headers, params=params, timeout=(10, 20))

    if response.status_code == 401 and profile is not None:
        new_token = refresh_spotify_tokens(profile)
        headers = {"Authorization": f"Bearer {new_token}"}
        response = session.get(SPOTIFY_RECENTLY_PLAYED_URL, headers=headers, params=params, timeout=(10, 20))

    if response.status_code == 429:
        if is_spotify_quota_exceeded(response):
            raise SpotifyQuotaExceededError()
        retry_after = response.headers.get("Retry-After", "60")
        raise RuntimeError(f"SPOTIFY_RATE_LIMIT:{retry_after}")
    if response.status_code == 401:
        raise SpotifyAuthError("Phiên liên kết Spotify đã hết hạn hoặc bị thu hồi. Vui lòng đăng nhập lại Spotify.")
    if response.status_code >= 500:
        raise SpotifyUpstreamError(f"Spotify API tạm thời gặp sự cố ({response.status_code}).")
    if response.status_code != 200:
        raise ValueError(f"Spotify recently-played request failed ({response.status_code})")

    return response.json()

def fetch_artist_from_spotify_api(access_token: str, artist_spotify_id: str, profile=None) -> dict | None:
    """Gọi Spotify lấy thông tin nghệ sĩ, dừng ngay khi cờ chặn bật hoặc hết quota."""
    ensure_spotify_sync_allowed("fetch_artist_from_spotify_api")
    if not artist_spotify_id:
        return None
    url = f"{SPOTIFY_ARTIST_URL}/{artist_spotify_id}"
    headers = {"Authorization": f"Bearer {access_token}"}
    session = get_spotify_session()
    try:
        response = session.get(url, headers=headers, timeout=(10, 15))
        if response.status_code == 429:
            if is_spotify_quota_exceeded(response):
                raise SpotifyQuotaExceededError()
            retry_after = _parse_retry_after_seconds(response.headers.get("Retry-After", "5"), default=5)
            time.sleep(retry_after)
            response = session.get(url, headers=headers, timeout=(10, 15))
            if response.status_code == 429 and is_spotify_quota_exceeded(response):
                raise SpotifyQuotaExceededError()
        elif response.status_code == 401 and profile:
            new_token = get_valid_access_token(profile)
            headers = {"Authorization": f"Bearer {new_token}"}
            response = session.get(url, headers=headers, timeout=(10, 15))
            if response.status_code == 429 and is_spotify_quota_exceeded(response):
                raise SpotifyQuotaExceededError()
        if response.status_code == 200:
            return response.json()
    except (SpotifyContainmentError, SpotifyQuotaExceededError):
        raise
    except Exception:
        pass
    return None

def sync_artist_images_from_spotify(user=None, limit: int = None, force: bool = False) -> dict:
    """Đồng bộ ảnh nghệ sĩ từ Spotify cho hồ sơ đang active và dừng ngay khi gặp lỗi chặn/quota."""
    ensure_spotify_sync_allowed("sync_artist_images_from_spotify")
    from users.models import User

    if user is None:
        user = User.objects.filter(spotify_profile__isnull=False, spotify_profile__is_sync_active=True).first()

    profile = getattr(user, 'spotify_profile', None) if user else None
    if not profile or not _is_profile_sync_active_in_db(profile):
        return {
            "total_checked": 0,
            "updated_count": 0,
            "skipped_count": 0,
            "error": "Không tìm thấy profile Spotify đang bật đồng bộ.",
        }

    access_token = get_valid_access_token(profile)

    qs = Artist.objects.filter(spotify_id__isnull=False).exclude(spotify_id='')
    if not force:
        qs = qs.exclude(image_url__startswith='https://i.scdn.co')

    if limit:
        qs = qs[:limit]

    artists_to_sync = list(qs)
    updated_count = 0
    skipped_count = 0

    try:
        for artist in artists_to_sync:
            ensure_spotify_sync_allowed("sync_artist_images_from_spotify")
            if not _is_profile_sync_active_in_db(profile):
                break
            data = fetch_artist_from_spotify_api(access_token, artist.spotify_id, profile=profile)
            if data:
                images = data.get("images", [])
                genres = data.get("genres", [])
                fields_to_update = []
                if images and images[0].get("url"):
                    artist.image_url = images[0]["url"]
                    fields_to_update.append("image_url")
                if genres and not artist.genres:
                    artist.genres = genres
                    fields_to_update.append("genres")
                if fields_to_update:
                    artist.save(update_fields=fields_to_update)
                    updated_count += 1
                else:
                    skipped_count += 1
            else:
                skipped_count += 1
            time.sleep(0.05)
    finally:
        if updated_count > 0:
            _invalidate_analytics_cache_safe(user.id)

    return {
        "total_checked": len(artists_to_sync),
        "updated_count": updated_count,
        "skipped_count": skipped_count
    }

def ingest_recently_played_payload(user, payload: dict) -> dict:
    """Xử lý payload Spotify: tách thực thể, khử trùng 2 tầng và bulk_create vào DB."""
    ensure_spotify_sync_allowed("ingest_recently_played_payload")
    items = payload.get("items", [])
    if not items:
        return {"scrobbled_count": 0, "tracks_processed": 0}

    # Tuan 1: Deduplication trong Memory theo cap (user_id, played_at)
    seen_events = set()
    unique_items = []
    for item in items:
        played_at_str = item.get("played_at")
        track_data = item.get("track")
        if not played_at_str or not track_data or not track_data.get("id"):
            continue

        played_at_dt = parse_iso_datetime(played_at_str)
        event_key = (user.id, played_at_dt)
        if event_key not in seen_events:
            seen_events.add(event_key)
            unique_items.append((played_at_dt, item))

    history_to_create = []
    tracks_to_feature_sync = []
    all_ingested_artists = set()

    with transaction.atomic():
        for played_at_dt, item in unique_items:
            track_dict = item.get("track", {})
            album_dict = track_dict.get("album", {})
            artists_list = track_dict.get("artists", [])
            context = item.get("context")
            context_type = context.get("type") if context else None

            # 1. Xu ly Artists
            artist_instances = []
            for art_data in artists_list:
                art_id = art_data.get("id")
                art_name = art_data.get("name") or "Unknown Artist"
                if not art_id:
                    continue
                artist_obj, _ = Artist.objects.get_or_create(
                    spotify_id=art_id,
                    defaults={"name": art_name}
                )
                artist_instances.append(artist_obj)
                if artist_obj.name:
                    all_ingested_artists.add(artist_obj.name)

            # 2. Xu ly Album
            album_obj = None
            if album_dict and album_dict.get("id"):
                alb_id = album_dict.get("id")
                alb_name = album_dict.get("name") or "Unknown Album"
                release_date = album_dict.get("release_date", "")
                images = album_dict.get("images", [])
                image_url = images[0].get("url") if images else None

                album_obj, _ = Album.objects.get_or_create(
                    spotify_id=alb_id,
                    defaults={
                        "name": alb_name,
                        "release_date": release_date,
                        "image_url": image_url,
                    }
                )
                if artist_instances:
                    album_obj.artists.add(*artist_instances)

            # 3. Xu ly Track
            track_id = track_dict.get("id")
            track_name = track_dict.get("name") or "Unknown Track"
            duration_ms = track_dict.get("duration_ms", 0)

            track_obj, created = Track.objects.get_or_create(
                spotify_id=track_id,
                defaults={
                    "name": track_name,
                    "duration_ms": duration_ms,
                    "album": album_obj,
                }
            )
            if created or not track_obj.features_synced:
                tracks_to_feature_sync.append(track_obj)

            if artist_instances:
                track_obj.artists.add(*artist_instances)

            # 4. Khoi tao ban ghi ListeningHistory
            history_to_create.append(
                ListeningHistory(
                    user=user,
                    track=track_obj,
                    played_at=played_at_dt,
                    context_type=context_type,
                    raw_spotify_data={
                        "track_name": track_name,
                        "popularity": track_dict.get("popularity"),
                    }
                )
            )

        # Dem chinh xac so ban ghi thuc su moi truoc khi bulk_create(ignore_conflicts=True)
        played_times = [dt for dt, _ in unique_items]
        existing_times_utc = {
            dt.astimezone(dt_timezone.utc)
            for dt in ListeningHistory.objects.filter(
                user=user, played_at__in=played_times
            ).values_list('played_at', flat=True)
        }
        new_items_count = sum(
            1 for dt, _ in unique_items if dt.astimezone(dt_timezone.utc) not in existing_times_utc
        )

        # Tuan 2: Ràng buộc Database voi bulk_create ignore_conflicts=True
        ListeningHistory.objects.bulk_create(
            history_to_create,
            ignore_conflicts=True
        )

    if all_ingested_artists:
        try:
            from analytics.services.calculations import register_unclassified_artists_batch
            register_unclassified_artists_batch(list(all_ingested_artists))
        except Exception:
            pass

    return {
        "scrobbled_count": new_items_count,
        "tracks_to_feature_sync": [t.spotify_id for t in tracks_to_feature_sync]
    }

def estimate_track_audio_features(track: Track) -> dict:
    """
    Uoc luong Audio Features thuc te dua tren thong tin nghe si, ten bai hat va thoi luong
    khi Spotify Web API chan endpoint /v1/audio-features (HTTP 403 doi voi app moi tu 11/2024).
    """
    import hashlib
    hash_val = int(hashlib.md5(track.spotify_id.encode('utf-8')).hexdigest()[:8], 16)
    variance = (hash_val % 100) / 1000.0

    artist_names = " ".join([a.name.lower() for a in track.artists.all()])
    track_name_lower = track.name.lower()

    edm_keywords = ["alan walker", "thefatrat", "k-391", "lost sky", "arc north", "mountkid", "tokyo machine", "marshmello", "martin garrix", "edm", "remix", "radio edit", "dubstep", "bass"]
    acoustic_keywords = ["acoustic", "piano", "ballad", "vũ", "charlie puth", "dhruv", "taylor", "lofi", "chill", "slowed", "indie"]
    pop_keywords = ["pop", "sơn tùng", "dua lipa", "the weeknd", "bruno mars", "lady gaga", "bts", "blackpink"]

    is_edm = any(kw in artist_names or kw in track_name_lower for kw in edm_keywords)
    is_acoustic = any(kw in artist_names or kw in track_name_lower for kw in acoustic_keywords)
    is_pop = any(kw in artist_names or kw in track_name_lower for kw in pop_keywords)

    if is_edm:
        danceability = min(0.95, 0.72 + variance)
        energy = min(0.98, 0.84 + variance)
        valence = min(0.90, 0.62 + variance)
        acousticness = max(0.04, 0.08 - variance / 2)
        tempo = 126.0 + (hash_val % 15)
    elif is_acoustic:
        danceability = max(0.25, 0.42 + variance)
        energy = max(0.20, 0.38 + variance)
        valence = max(0.25, 0.45 + variance)
        acousticness = min(0.92, 0.75 + variance)
        tempo = 88.0 + (hash_val % 20)
    elif is_pop:
        danceability = min(0.90, 0.68 + variance)
        energy = min(0.88, 0.70 + variance)
        valence = min(0.85, 0.65 + variance)
        acousticness = max(0.10, 0.25 - variance / 2)
        tempo = 112.0 + (hash_val % 22)
    else:
        danceability = 0.55 + ((hash_val % 25) / 100.0)
        energy = 0.58 + (((hash_val >> 2) % 30) / 100.0)
        valence = 0.52 + (((hash_val >> 4) % 25) / 100.0)
        acousticness = 0.25 + (((hash_val >> 6) % 25) / 100.0)
        tempo = 105.0 + (hash_val % 30)

    return {
        "danceability": round(danceability, 3),
        "energy": round(energy, 3),
        "valence": round(valence, 3),
        "acousticness": round(acousticness, 3),
        "tempo": round(tempo, 1),
    }

def sync_audio_features_for_unsynced_tracks(access_token: str = "", limit: int = 50) -> int:
    """Đồng bộ Audio Features trực tiếp qua luồng DSP khi cờ chặn tắt (đã bỏ endpoint cũ)."""
    ensure_spotify_sync_allowed("sync_audio_features_for_unsynced_tracks")
    unsynced_tracks = list(Track.objects.filter(features_synced=False)[:limit])
    if not unsynced_tracks:
        return 0

    from tracker.services.audio_dsp import enrich_track_with_dsp_and_artwork

    updated_count = 0
    for track in unsynced_tracks:
        ensure_spotify_sync_allowed("sync_audio_features_for_unsynced_tracks")
        enrich_track_with_dsp_and_artwork(track, sync_artist_image=True)
        updated_count += 1

    return updated_count

def sync_user_recently_played_pipeline(user) -> dict:
    """Pipeline đồng bộ lịch sử nghe nhạc, kiểm tra cờ chặn và trạng thái kết nối từng bước."""
    ensure_spotify_sync_allowed("sync_user_recently_played_pipeline")
    profile = SpotifyProfile.objects.filter(user=user).first()
    if not profile or not profile.is_sync_active:
        return {"status": "skipped", "reason": "Sync inactive hoặc chưa liên kết Spotify profile."}

    def _assert_can_continue() -> bool:
        """Kiểm tra cờ chặn và trạng thái is_sync_active mới nhất trong DB trước mỗi bước."""
        ensure_spotify_sync_allowed("sync_user_recently_played_pipeline")
        return _is_profile_sync_active_in_db(profile)

    if not _assert_can_continue():
        return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify."}

    access_token = get_valid_access_token(profile)

    if not _assert_can_continue():
        return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify."}

    now = timezone.now()
    one_day_ago = now - timedelta(days=1)
    last_played = (
        ListeningHistory.objects.filter(user=user)
        .order_by('-played_at')
        .values_list('played_at', flat=True)
        .first()
    )

    total_scrobbled = 0
    sync_mode = "latest_50"
    history_written = False
    cache_invalidated = False

    # Nếu có bản ghi cuối cùng trong DB thuộc 1 ngày gần nhất: cập nhật tiếp từ mốc đó.
    if last_played and last_played >= one_day_ago:
        sync_mode = "from_last_played"
        after_ms = int(last_played.timestamp() * 1000)
        payload = fetch_recently_played_from_api(access_token, after_ms=after_ms, limit=50, profile=profile)
        items = payload.get("items", [])

        if items:
            if not _assert_can_continue():
                return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify trước khi ghi dữ liệu."}
            ingest_res = ingest_recently_played_payload(user, payload)
            scrobbled = ingest_res.get("scrobbled_count", 0)
            total_scrobbled += scrobbled
            if scrobbled > 0:
                history_written = True

            # Phát hiện khoảng trống dữ liệu do Spotify giới hạn 50 bài.
            if len(items) == 50:
                try:
                    oldest_item_time = parse_iso_datetime(items[-1]["played_at"])
                    time_gap_seconds = (oldest_item_time - last_played).total_seconds()
                    if time_gap_seconds > 7200:
                        logger.warning(
                            f"[DATA_GAP_DETECTED] User '{user.username}': Phat hien khoang trong "
                            f"{time_gap_seconds / 3600:.1f}h giua ban ghi DB ({last_played.isoformat()}) "
                            f"va bai cu nhat Spotify tra ve ({oldest_item_time.isoformat()}). "
                            f"Cac bai hat o giua da bi troi khoi bo dem 50 bai cua Spotify."
                        )
                except Exception as gap_err:
                    logger.debug(f"Gap detection check error: {gap_err}")
        else:
            # Fallback kiểm tra 50 bài gần nhất (không after) để chống lệch đồng hồ máy chủ.
            if not _assert_can_continue():
                return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify."}
            fallback_payload = fetch_recently_played_from_api(access_token, after_ms=None, limit=50, profile=profile)
            if not _assert_can_continue():
                return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify trước khi ghi dữ liệu."}
            fallback_ingest = ingest_recently_played_payload(user, fallback_payload)
            scrobbled = fallback_ingest.get("scrobbled_count", 0)
            total_scrobbled += scrobbled
            if scrobbled > 0:
                history_written = True
    else:
        # Mặc định lấy 50 bài gần nhất khi DB chưa có hoặc bản ghi cuối đã quá 1 ngày.
        sync_mode = "latest_50"
        payload = fetch_recently_played_from_api(access_token, after_ms=None, limit=50, profile=profile)
        if not _assert_can_continue():
            return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify trước khi ghi dữ liệu."}
        ingest_res = ingest_recently_played_payload(user, payload)
        scrobbled = ingest_res.get("scrobbled_count", 0)
        total_scrobbled += scrobbled
        if scrobbled > 0:
            history_written = True

    try:
        # Cập nhật lại token nếu bước fetch vừa refresh khi gặp HTTP 401.
        access_token = profile.get_access_token() or access_token

        if not _assert_can_continue():
            return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify."}

        # Đồng bộ Audio Features cho các bài hát chưa có features qua luồng DSP.
        features_synced_count = sync_audio_features_for_unsynced_tracks(access_token, limit=100)

        if not _assert_can_continue():
            return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify."}

        # Đồng bộ avatar từ Spotify cho các nghệ sĩ mới chưa có ảnh.
        sync_artist_images_from_spotify(user=user, limit=20, force=False)

        ensure_spotify_sync_allowed("sync_user_recently_played_pipeline")
        now_ts = timezone.now()
        updated_rows = SpotifyProfile.objects.filter(
            pk=profile.pk, is_sync_active=True
        ).update(last_synced_at=now_ts, updated_at=now_ts)
        if updated_rows == 0:
            return {"status": "skipped", "reason": "Người dùng đã ngắt kết nối Spotify trong quá trình đồng bộ."}
        profile.last_synced_at = now_ts
        profile.updated_at = now_ts

        _invalidate_analytics_cache_safe(user.id)
        cache_invalidated = True

        return {
            "status": "success",
            "sync_mode": sync_mode,
            "scrobbled_count": total_scrobbled,
            "features_synced_count": features_synced_count,
            "last_synced_at": profile.last_synced_at.isoformat(),
        }
    finally:
        # Đảm bảo xóa cache analytics nếu lịch sử nghe đã được ghi dù giai đoạn sau bị dừng.
        if history_written and not cache_invalidated:
            _invalidate_analytics_cache_safe(user.id)
