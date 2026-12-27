from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
from django.test import TestCase
from django.contrib.auth.models import User
from django.db.utils import IntegrityError
from rest_framework.test import APIClient
from rest_framework import status

from users.models import SpotifyProfile
from tracker.models import Artist, Album, Track, ListeningHistory
from tracker.services.ingestion import (
    parse_iso_datetime,
    ingest_recently_played_payload,
    sync_audio_features_for_unsynced_tracks,
    sync_artist_images_from_spotify,
)
from tracker.tasks import scheduled_scrobble_all_users

SAMPLE_SPOTIFY_PAYLOAD = {
    "items": [
        {
            "track": {
                "id": "track_001",
                "name": "Knights of Cydonia",
                "duration_ms": 366093,
                "album": {
                    "id": "album_001",
                    "name": "Black Holes and Revelations",
                    "release_date": "2006-07-03",
                    "images": [{"url": "https://example.com/muse.jpg"}]
                },
                "artists": [{"id": "artist_001", "name": "Muse"}]
            },
            "played_at": "2026-10-06T08:15:20.100Z",
            "context": {"type": "album"}
        },
        {
            "track": {
                "id": "track_002",
                "name": "Starboy",
                "duration_ms": 230453,
                "album": {
                    "id": "album_002",
                    "name": "Starboy",
                    "release_date": "2016-11-25",
                    "images": [{"url": "https://example.com/starboy.jpg"}]
                },
                "artists": [{"id": "artist_002", "name": "The Weeknd"}]
            },
            "played_at": "2026-10-06T08:08:10.500Z",
            "context": {"type": "playlist"}
        }
    ]
}

class IngestionServiceTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="test_user_ingest")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="spotify_user_ingest",
            display_name="Ingest User",
            is_sync_active=True
        )

    def test_parse_iso_datetime(self):
        dt = parse_iso_datetime("2026-10-06T08:15:20.100Z")
        self.assertIsInstance(dt, datetime)
        self.assertEqual(dt.year, 2026)
        self.assertEqual(dt.month, 10)
        self.assertEqual(dt.day, 6)

    def test_cursor_calculation(self):
        dt = parse_iso_datetime("2026-10-06T08:15:20.100Z")
        cursor_ms = int(dt.timestamp() * 1000)
        self.assertGreater(cursor_ms, 0)
        self.assertIsInstance(cursor_ms, int)

    def test_ingest_payload_creates_entities(self):
        result = ingest_recently_played_payload(self.user, SAMPLE_SPOTIFY_PAYLOAD)
        self.assertEqual(result["scrobbled_count"], 2)

        # Check DB entities
        self.assertEqual(Artist.objects.count(), 2)
        self.assertEqual(Album.objects.count(), 2)
        self.assertEqual(Track.objects.count(), 2)
        self.assertEqual(ListeningHistory.objects.count(), 2)

        track_1 = Track.objects.get(spotify_id="track_001")
        self.assertEqual(track_1.name, "Knights of Cydonia")
        self.assertEqual(track_1.album.name, "Black Holes and Revelations")
        self.assertEqual(track_1.artists.first().name, "Muse")

    def test_deduplication_two_tier(self):
        # First ingest
        ingest_recently_played_payload(self.user, SAMPLE_SPOTIFY_PAYLOAD)
        self.assertEqual(ListeningHistory.objects.count(), 2)

        # Second ingest with identical payload (should skip duplicates)
        result_2 = ingest_recently_played_payload(self.user, SAMPLE_SPOTIFY_PAYLOAD)
        # Database count remains 2
        self.assertEqual(ListeningHistory.objects.count(), 2)
        self.assertEqual(result_2["scrobbled_count"], 0)

    def test_database_unique_constraint_enforcement(self):
        track = Track.objects.create(spotify_id="trk_unique", name="Unique Track")
        played_at = datetime(2026, 10, 6, 12, 0, 0, tzinfo=dt_timezone.utc)

        ListeningHistory.objects.create(user=self.user, track=track, played_at=played_at)
        with self.assertRaises(IntegrityError):
            ListeningHistory.objects.create(user=self.user, track=track, played_at=played_at)

    def test_audio_features_sync(self):
        """Xác nhận sync_audio_features_for_unsynced_tracks chuyển thẳng sang DSP, không gọi endpoint cũ."""
        track = Track.objects.create(spotify_id="trk_audio", name="Audio Track", features_synced=False)

        def _fake_dsp_enrich(target_track, sync_artist_image=True):
            """Giả lập cập nhật đặc trưng âm thanh DSP cho bài hát."""
            target_track.danceability = 0.75
            target_track.energy = 0.82
            target_track.valence = 0.65
            target_track.acousticness = 0.12
            target_track.tempo = 128.5
            target_track.features_synced = True
            target_track.features_source = "dsp_preview"
            target_track.save(
                update_fields=[
                    "danceability",
                    "energy",
                    "valence",
                    "acousticness",
                    "tempo",
                    "features_synced",
                    "features_source",
                ]
            )
            return True

        with patch("tracker.services.audio_dsp.enrich_track_with_dsp_and_artwork", side_effect=_fake_dsp_enrich) as mock_dsp, patch(
            "requests.sessions.Session.request"
        ) as mock_req:
            count = sync_audio_features_for_unsynced_tracks(access_token="fake_token")

        self.assertEqual(count, 1)
        mock_dsp.assert_called_once_with(track, sync_artist_image=True)
        mock_req.assert_not_called()
        track.refresh_from_db()
        self.assertTrue(track.features_synced)
        self.assertEqual(track.features_source, "dsp_preview")
        self.assertEqual(track.danceability, 0.75)
        self.assertEqual(track.tempo, 128.5)

    def test_sync_artist_images_from_spotify(self):
        artist = Artist.objects.create(spotify_id="art_sync_1", name="Artist Sync Test", image_url=None)
        mock_artist_data = {
            "id": "art_sync_1",
            "name": "Artist Sync Test",
            "images": [{"url": "https://i.scdn.co/image/test_art_sync_img"}],
            "genres": ["indie pop", "v-pop"]
        }
        with patch('tracker.services.ingestion.get_valid_access_token', return_value="mock_token"), \
             patch('tracker.services.ingestion.fetch_artist_from_spotify_api', return_value=mock_artist_data):
            res = sync_artist_images_from_spotify(user=self.user, force=True)
            self.assertEqual(res["updated_count"], 1)
            artist.refresh_from_db()
            self.assertEqual(artist.image_url, "https://i.scdn.co/image/test_art_sync_img")
            self.assertEqual(artist.genres, ["indie pop", "v-pop"])

class CeleryTasksTest(TestCase):
    def setUp(self):
        self.user_active = User.objects.create_user(username="u_active")
        SpotifyProfile.objects.create(user=self.user_active, spotify_id="sp_active", is_sync_active=True)

        self.user_inactive = User.objects.create_user(username="u_inactive")
        SpotifyProfile.objects.create(user=self.user_inactive, spotify_id="sp_inactive", is_sync_active=False)

    @patch('tracker.tasks.sync_user_recently_played_task.delay')
    def test_scheduled_scrobble_dispatches_active_users_only(self, mock_delay):
        res = scheduled_scrobble_all_users()
        self.assertEqual(res["dispatched_users_count"], 1)
        mock_delay.assert_called_once_with(self.user_active.id)

class TrackerAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="api_tracker_user")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_tracker_api",
            display_name="Tracker API User",
            is_sync_active=True
        )
        self.client.force_authenticate(user=self.user)

        # Create sample history
        self.track = Track.objects.create(spotify_id="api_trk_1", name="API Test Track", duration_ms=200000)
        self.history = ListeningHistory.objects.create(
            user=self.user,
            track=self.track,
            played_at=datetime(2026, 10, 6, 10, 0, 0, tzinfo=dt_timezone.utc)
        )

    def test_get_history_endpoint(self):
        response = self.client.get('/api/tracker/history/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["track"]["name"], "API Test Track")

    def test_get_status_endpoint(self):
        response = self.client.get('/api/tracker/status/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data["is_sync_active"])
        self.assertEqual(data["total_scrobbles"], 1)

class AutoSyncCommandTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="auto_sync_test_user")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_auto_sync_1",
            display_name="Auto Sync User",
            is_sync_active=True
        )

    @patch('tracker.management.commands.run_auto_sync.sync_user_recently_played_pipeline')
    def test_run_auto_sync_once(self, mock_sync):
        from django.core.management import call_command
        from io import StringIO

        mock_sync.return_value = {
            "status": "success",
            "scrobbled_count": 5,
            "features_synced_count": 5,
            "sync_mode": "latest_50"
        }

        out = StringIO()
        call_command('run_auto_sync', '--once', '--interval', '1', stdout=out)
        output_str = out.getvalue()

        self.assertIn("Khoi dong Auto-Sync Daemon", output_str)
        self.assertIn("auto_sync_test_user", output_str)
        self.assertIn("new_tracks=5", output_str)
        self.assertIn("Da dung Auto-Sync Daemon an toan.", output_str)
        mock_sync.assert_called_once_with(self.user)


class Phase1TrackerReliabilityTests(TestCase):
    """Kiem thu bo sung Phase 1 cho ingestion count, features_source va enrich flags."""

    def setUp(self):
        from django.contrib.auth.models import User
        self.user = User.objects.create_user(username="p1_tracker_user", password="pw")

    def test_ingest_mixed_duplicate_and_new_counts_only_new(self):
        payload_1 = {
            "items": [
                {
                    "played_at": "2026-10-01T10:00:00Z",
                    "track": {
                        "id": "p1_tr_1",
                        "name": "Track One",
                        "duration_ms": 200000,
                        "popularity": 70,
                        "artists": [{"id": "p1_art_1", "name": "Artist One"}],
                        "album": {"id": "p1_alb_1", "name": "Album One", "images": []},
                    },
                }
            ]
        }
        payload_2 = {
            "items": [
                {
                    "played_at": "2026-10-01T10:00:00+00:00",
                    "track": payload_1["items"][0]["track"],
                },
                {
                    "played_at": "2026-10-01T10:05:00Z",
                    "track": {
                        "id": "p1_tr_2",
                        "name": "Track Two",
                        "duration_ms": 210000,
                        "popularity": 75,
                        "artists": [{"id": "p1_art_1", "name": "Artist One"}],
                        "album": {"id": "p1_alb_1", "name": "Album One", "images": []},
                    },
                },
            ]
        }
        res1 = ingest_recently_played_payload(self.user, payload_1)
        self.assertEqual(res1["scrobbled_count"], 1)
        res2 = ingest_recently_played_payload(self.user, payload_2)
        self.assertEqual(res2["scrobbled_count"], 1)
        self.assertEqual(ListeningHistory.objects.filter(user=self.user).count(), 2)

    def test_track_features_source_in_serializer_and_spotify_sync(self):
        """Xác nhận serializer giữ nhãn spotify cũ và sync mới không gọi /v1/audio-features."""
        from unittest.mock import patch, MagicMock
        from tracker.serializers import TrackSerializer
        from tracker.services.ingestion import sync_audio_features_for_unsynced_tracks

        art = Artist.objects.create(spotify_id="p1_fs_art", name="FS Artist")
        legacy_track = Track.objects.create(
            spotify_id="p1_fs_legacy",
            name="Legacy Spotify Track",
            duration_ms=180000,
            features_synced=True,
            features_source="spotify",
        )
        legacy_track.artists.add(art)
        self.assertEqual(TrackSerializer(legacy_track).data["features_source"], "spotify")

        tr = Track.objects.create(
            spotify_id="p1_fs_tr",
            name="FS Track",
            duration_ms=180000,
            features_synced=False,
        )
        tr.artists.add(art)

        empty_resp = MagicMock(status_code=200, headers={})
        empty_resp.json.return_value = {"data": [], "results": []}
        with patch("requests.sessions.Session.request", return_value=empty_resp) as mock_req:
            sync_audio_features_for_unsynced_tracks("fake_access_token")

        called_urls = [str(call.args[1] if len(call.args) > 1 else call.kwargs.get("url", "")) for call in mock_req.call_args_list]
        self.assertFalse(any("/v1/audio-features" in url for url in called_urls))
        tr.refresh_from_db()
        self.assertTrue(tr.features_synced)
        self.assertEqual(tr.features_source, "estimated")
        self.assertEqual(TrackSerializer(tr).data["features_source"], "estimated")

    def test_dsp_enrichment_sets_estimated_when_no_preview(self):
        from unittest.mock import patch
        from tracker.services.audio_dsp import enrich_track_with_dsp_and_artwork

        art = Artist.objects.create(spotify_id="p1_dsp_art", name="DSP Artist")
        tr = Track.objects.create(
            spotify_id="p1_dsp_tr",
            name="DSP Fallback Track",
            duration_ms=190000,
            features_synced=False,
        )
        tr.artists.add(art)
        with patch("tracker.services.audio_dsp.discover_track_multimedia", return_value=None):
            enrich_track_with_dsp_and_artwork(tr)

        tr.refresh_from_db()
        self.assertTrue(tr.features_synced)
        self.assertEqual(tr.features_source, "estimated")

    def test_enrich_existing_tracks_command_flags(self):
        from io import StringIO
        from unittest.mock import patch
        from django.core.management import call_command

        Track.objects.create(spotify_id="c_sp", name="Sp", duration_ms=1000, features_synced=True, features_source="spotify")
        Track.objects.create(spotify_id="c_leg", name="Leg", duration_ms=1000, features_synced=True, features_source="legacy_unknown")
        Track.objects.create(spotify_id="c_est", name="Est", duration_ms=1000, features_synced=True, features_source="estimated")
        Track.objects.create(spotify_id="c_un", name="Un", duration_ms=1000, features_synced=False, features_source="unavailable")

        with patch("tracker.management.commands.enrich_existing_tracks.enrich_track_with_dsp_and_artwork", return_value=True) as mock_enrich:
            call_command("enrich_existing_tracks", "--only-missing", stdout=StringIO())
            called_ids = {call.args[0].spotify_id for call in mock_enrich.call_args_list}
            self.assertEqual(called_ids, {"c_un"})

            mock_enrich.reset_mock()
            call_command("enrich_existing_tracks", stdout=StringIO())
            called_ids_default = {call.args[0].spotify_id for call in mock_enrich.call_args_list}
            self.assertEqual(called_ids_default, {"c_leg", "c_est", "c_un"})

            mock_enrich.reset_mock()
            call_command("enrich_existing_tracks", "--force", stdout=StringIO())
            called_ids_force = {call.args[0].spotify_id for call in mock_enrich.call_args_list}
            self.assertEqual(called_ids_force, {"c_sp", "c_leg", "c_est", "c_un"})

    def test_sync_pipeline_two_hour_gap_logs_without_nameerror(self):
        from unittest.mock import patch
        from datetime import timedelta
        from django.utils import timezone
        from tracker.services.ingestion import sync_user_recently_played_pipeline
        from users.models import SpotifyProfile
        from users.services.encryption import encrypt_token

        tr = Track.objects.create(spotify_id="p1_gap_tr", name="Gap Track", duration_ms=180000, features_synced=True)
        ListeningHistory.objects.create(
            user=self.user,
            track=tr,
            played_at=timezone.now() - timedelta(hours=4),
        )
        SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_gap_user",
            display_name="Gap User",
            encrypted_access_token=encrypt_token("fake_access"),
            encrypted_refresh_token=encrypt_token("fake_refresh"),
            token_expires_at=timezone.now() + timedelta(hours=1),
        )

        with patch("tracker.services.ingestion.fetch_recently_played_from_api", return_value={"items": []}), \
             patch("tracker.services.ingestion.sync_audio_features_for_unsynced_tracks", return_value=0):
            res = sync_user_recently_played_pipeline(self.user)

        self.assertEqual(res["scrobbled_count"], 0)


class ManualSyncErrorHandlingTest(TestCase):
    """Kiem thu phan loai loi mang/xac thuc Spotify va co che retry an toan khi sync."""

    def setUp(self):
        from datetime import timedelta
        from django.utils import timezone
        from users.services.encryption import encrypt_token

        self.client = APIClient()
        self.user = User.objects.create_user(username="sync_err_user", password="pass_sync_123")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_sync_err",
            display_name="Sync Err User",
            encrypted_access_token=encrypt_token("old_acc"),
            encrypted_refresh_token=encrypt_token("valid_ref"),
            token_expires_at=timezone.now() + timedelta(hours=1),
            is_sync_active=True,
        )
        self.client.force_authenticate(user=self.user)

    def test_manual_sync_maps_timeout_and_upstream_and_auth_and_rate_limit(self):
        import requests
        from tracker.services.ingestion import SpotifyUpstreamError
        from users.services.spotify_auth import SpotifyAuthError

        with patch(
            "tracker.views.sync_user_recently_played_pipeline",
            side_effect=requests.exceptions.ConnectTimeout("timed out"),
        ):
            r_timeout = self.client.post("/api/tracker/sync/")
        self.assertEqual(r_timeout.status_code, status.HTTP_504_GATEWAY_TIMEOUT)
        self.assertIn("error", r_timeout.json())

        with patch(
            "tracker.views.sync_user_recently_played_pipeline",
            side_effect=requests.exceptions.ConnectionError("reset"),
        ):
            r_conn = self.client.post("/api/tracker/sync/")
        self.assertEqual(r_conn.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

        with patch(
            "tracker.views.sync_user_recently_played_pipeline",
            side_effect=SpotifyUpstreamError("Spotify 502"),
        ):
            r_up = self.client.post("/api/tracker/sync/")
        self.assertEqual(r_up.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

        with patch(
            "tracker.views.sync_user_recently_played_pipeline",
            side_effect=SpotifyAuthError("Token het han"),
        ):
            r_auth = self.client.post("/api/tracker/sync/")
        self.assertEqual(r_auth.status_code, status.HTTP_401_UNAUTHORIZED)

        with patch(
            "tracker.views.sync_user_recently_played_pipeline",
            side_effect=RuntimeError("SPOTIFY_RATE_LIMIT:120"),
        ):
            r_rate = self.client.post("/api/tracker/sync/")
        self.assertEqual(r_rate.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(r_rate.json()["retry_after_seconds"], 120)

    def test_fetch_recently_played_refreshes_once_on_401(self):
        from unittest.mock import MagicMock
        from tracker.services.ingestion import fetch_recently_played_from_api

        resp_401 = MagicMock(status_code=401, headers={}, text="Unauthorized")
        resp_200 = MagicMock(status_code=200, headers={})
        resp_200.json.return_value = {"items": [{"id": "ok"}]}

        mock_session = MagicMock()
        mock_session.get.side_effect = [resp_401, resp_200]

        with patch("tracker.services.ingestion.get_spotify_session", return_value=mock_session), patch(
            "tracker.services.ingestion.refresh_spotify_tokens", return_value="new_tok"
        ) as mock_refresh:
            data = fetch_recently_played_from_api("old_tok", profile=self.profile)

        mock_refresh.assert_called_once_with(self.profile)
        self.assertEqual(mock_session.get.call_count, 2)
        self.assertEqual(mock_session.get.call_args_list[1].kwargs["headers"]["Authorization"], "Bearer new_tok")
        self.assertEqual(data, {"items": [{"id": "ok"}]})

    def test_spotify_session_retry_policy(self):
        from users.services.spotify_auth import get_spotify_session

        sess_retry = get_spotify_session(retries=1)
        retry_cfg = sess_retry.get_adapter("https://").max_retries
        self.assertEqual(retry_cfg.total, 1)
        self.assertEqual(set(retry_cfg.status_forcelist), {500, 502, 503, 504})
        self.assertNotIn(429, retry_cfg.status_forcelist)

        sess_no_retry = get_spotify_session(retries=0)
        no_retry_cfg = sess_no_retry.get_adapter("https://").max_retries
        self.assertEqual(no_retry_cfg.total, 0)


class SpotifyContainmentTrackerTests(TestCase):
    """Kiểm thử cờ chặn đồng bộ Spotify, tầng dưới DSP, loại bỏ audio-features và quota 429."""

    def setUp(self):
        """Khởi tạo dữ liệu mẫu cô lập cho các kiểm thử containment của tracker."""
        from datetime import timedelta
        from django.utils import timezone
        from users.services.encryption import encrypt_token

        self.client = APIClient()
        self.user = User.objects.create_user(username="contain_tracker_user", password="pw")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_contain_tracker",
            display_name="Contain Tracker User",
            encrypted_access_token=encrypt_token("valid_acc_tok"),
            encrypted_refresh_token=encrypt_token("valid_ref_tok"),
            token_expires_at=timezone.now() + timedelta(hours=1),
            is_sync_active=True,
        )
        self.artist = Artist.objects.create(
            spotify_id="art_contain_1",
            name="Contain Artist One",
            image_url=None,
        )
        self.track = Track.objects.create(
            spotify_id="trk_contain_1",
            name="Contain Track One",
            duration_ms=200000,
            danceability=0.0,
            energy=0.0,
            valence=0.0,
            acousticness=0.0,
            tempo=0.0,
            features_synced=False,
            features_source="unavailable",
        )
        self.track.artists.add(self.artist)
        self.client.force_authenticate(user=self.user)

    def test_t2_manual_sync_blocked_returns_503_zero_requests(self):
        """Xác nhận API sync trả HTTP 503 đúng code, 0 request và không thêm lịch sử nghe."""
        from unittest.mock import MagicMock
        from django.test import override_settings

        history_before = ListeningHistory.objects.count()
        mock_resp = MagicMock(status_code=200, headers={})
        mock_resp.json.return_value = {"items": []}

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "requests.sessions.Session.request", return_value=mock_resp
        ) as mock_req:
            response = self.client.post("/api/tracker/sync/")

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        body = response.json()
        self.assertEqual(body.get("code"), "SPOTIFY_CONTAINMENT")
        self.assertTrue(body.get("error"))
        self.assertEqual(mock_req.call_count, 0)
        self.assertEqual(ListeningHistory.objects.count(), history_before)

    def test_t6_tracker_and_dsp_lower_layer_guards_block_requests_and_writes(self):
        """Xác nhận mọi hàm tầng dưới tracker và DSP ném SpotifyContainmentError, 0 request và 0 ghi DB."""
        from unittest.mock import MagicMock
        from django.test import override_settings
        from config.containment import SpotifyContainmentError
        from tracker.services.audio_dsp import (
            discover_track_multimedia,
            enrich_track_with_dsp_and_artwork,
            extract_dsp_features_from_preview,
        )
        from tracker.services.ingestion import (
            fetch_artist_from_spotify_api,
            fetch_recently_played_from_api,
            sync_artist_images_from_spotify,
            sync_audio_features_for_unsynced_tracks,
            sync_user_recently_played_pipeline,
        )

        mock_resp = MagicMock(status_code=200, headers={}, content=b"")
        mock_resp.json.return_value = {"items": [], "data": [], "results": []}

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "requests.sessions.Session.request", return_value=mock_resp
        ) as mock_req:
            with self.assertRaises(SpotifyContainmentError):
                sync_user_recently_played_pipeline(self.user)
            with self.assertRaises(SpotifyContainmentError):
                fetch_recently_played_from_api("tok", profile=self.profile)
            with self.assertRaises(SpotifyContainmentError):
                fetch_artist_from_spotify_api("tok", self.artist.spotify_id, profile=self.profile)
            with self.assertRaises(SpotifyContainmentError):
                sync_artist_images_from_spotify(user=self.user, force=True)
            with self.assertRaises(SpotifyContainmentError):
                ingest_recently_played_payload(self.user, SAMPLE_SPOTIFY_PAYLOAD)
            with self.assertRaises(SpotifyContainmentError):
                sync_audio_features_for_unsynced_tracks("tok", limit=10)
            with self.assertRaises(SpotifyContainmentError):
                discover_track_multimedia("Song", "Artist")
            with self.assertRaises(SpotifyContainmentError):
                extract_dsp_features_from_preview("https://example.com/preview.mp3")
            with self.assertRaises(SpotifyContainmentError):
                enrich_track_with_dsp_and_artwork(self.track, sync_artist_image=True)

        self.assertEqual(mock_req.call_count, 0)
        self.assertEqual(ListeningHistory.objects.count(), 0)
        self.track.refresh_from_db()
        self.artist.refresh_from_db()
        self.assertFalse(self.track.features_synced)
        self.assertEqual(self.track.features_source, "unavailable")
        self.assertEqual(self.track.danceability, 0.0)
        self.assertEqual(self.track.energy, 0.0)
        self.assertEqual(self.track.valence, 0.0)
        self.assertEqual(self.track.acousticness, 0.0)
        self.assertEqual(self.track.tempo, 0.0)
        self.assertIsNone(self.artist.image_url)

    def test_t6_enrich_containment_turned_on_mid_flight_does_not_write(self):
        """Xác nhận cờ bật sau discover hoặc trong extract đều ném lỗi, không fallback heuristic và không ghi DB."""
        from django.conf import settings
        from django.test import override_settings
        from config.containment import SpotifyContainmentError
        from tracker.services.audio_dsp import enrich_track_with_dsp_and_artwork

        fake_assets = {
            "source": "deezer",
            "preview_url": "https://example.com/p.mp3",
            "artist_picture": "https://example.com/art.jpg",
        }

        def _discover_then_enable(title, artist_name):
            """Giả lập cờ chặn bật ngay sau khi discover trả về preview và ảnh."""
            settings.SPOTIFY_CONTAINMENT_ENABLED = True
            return fake_assets

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False), patch(
            "tracker.services.audio_dsp.discover_track_multimedia", side_effect=_discover_then_enable
        ), patch("tracker.services.ingestion.estimate_track_audio_features") as mock_est:
            with self.assertRaises(SpotifyContainmentError):
                enrich_track_with_dsp_and_artwork(self.track, sync_artist_image=True)
            mock_est.assert_not_called()

        self.track.refresh_from_db()
        self.artist.refresh_from_db()
        self.assertFalse(self.track.features_synced)
        self.assertEqual(self.track.features_source, "unavailable")
        self.assertIsNone(self.artist.image_url)

        def _extract_then_enable(url):
            """Giả lập cờ chặn bật trong quá trình trích xuất sóng âm DSP."""
            settings.SPOTIFY_CONTAINMENT_ENABLED = True
            raise SpotifyContainmentError()

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False), patch(
            "tracker.services.audio_dsp.discover_track_multimedia", return_value=fake_assets
        ), patch(
            "tracker.services.audio_dsp.extract_dsp_features_from_preview", side_effect=_extract_then_enable
        ), patch("tracker.services.ingestion.estimate_track_audio_features") as mock_est:
            with self.assertRaises(SpotifyContainmentError):
                enrich_track_with_dsp_and_artwork(self.track, sync_artist_image=False)
            mock_est.assert_not_called()

        self.track.refresh_from_db()
        self.artist.refresh_from_db()
        self.assertFalse(self.track.features_synced)
        self.assertEqual(self.track.features_source, "unavailable")
        self.assertIsNone(self.artist.image_url)

    def test_t4_queued_task_no_retry_and_dispatcher_zero_delay(self):
        """Xác nhận task có sẵn trong queue không retry, 0 request và dispatcher không gọi delay."""
        from django.test import override_settings
        from tracker.tasks import sync_user_recently_played_task

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "requests.sessions.Session.request"
        ) as mock_req, patch.object(
            sync_user_recently_played_task, "retry", side_effect=AssertionError("Không được phép retry")
        ) as mock_retry:
            res = sync_user_recently_played_task.apply(args=[self.user.id]).get()

        self.assertEqual(res["status"], "blocked")
        self.assertEqual(res["code"], "SPOTIFY_CONTAINMENT")
        mock_req.assert_not_called()
        mock_retry.assert_not_called()

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "tracker.tasks.sync_user_recently_played_task.delay"
        ) as mock_delay:
            dispatch_res = scheduled_scrobble_all_users()

        self.assertEqual(dispatch_res["status"], "blocked")
        self.assertEqual(dispatch_res["dispatched_users_count"], 0)
        mock_delay.assert_not_called()

    def test_t5_tracker_cli_commands_exit_immediately_when_contained(self):
        """Xác nhận 3 lệnh CLI tracker thoát ngay, 0 request và không ghi DB khi cờ chặn bật."""
        from io import StringIO
        from django.core.management import call_command
        from django.test import override_settings

        commands = [
            ("run_auto_sync", ["--once", "--interval", "1"]),
            ("sync_spotify_artist_images", ["--force"]),
            ("enrich_existing_tracks", ["--force"]),
        ]
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "requests.sessions.Session.request"
        ) as mock_req:
            for cmd_name, cmd_args in commands:
                out = StringIO()
                call_command(cmd_name, *cmd_args, stdout=out)
                self.assertIn("tạm khóa", out.getvalue())

        mock_req.assert_not_called()
        self.track.refresh_from_db()
        self.artist.refresh_from_db()
        self.assertFalse(self.track.features_synced)
        self.assertEqual(self.track.features_source, "unavailable")
        self.assertIsNone(self.artist.image_url)

    def test_t8_pipeline_never_calls_audio_features_when_flag_off(self):
        """Xác nhận cờ tắt vẫn không còn hàm/URL /v1/audio-features và pipeline không bao giờ gọi."""
        from unittest.mock import MagicMock
        from tracker.services import ingestion

        self.assertFalse(hasattr(ingestion, "fetch_audio_features_from_api"))
        self.assertFalse(hasattr(ingestion, "SPOTIFY_AUDIO_FEATURES_URL"))

        called_urls = []

        def _fake_http(method, url, *args, **kwargs):
            """Ghi lại mọi URL đã gọi và trả payload giả cho pipeline."""
            called_urls.append(url)
            resp = MagicMock(status_code=200, headers={})
            if "recently-played" in url:
                resp.json.return_value = SAMPLE_SPOTIFY_PAYLOAD
            elif "api.spotify.com/v1/artists" in url:
                resp.json.return_value = {"images": [], "genres": []}
            else:
                resp.json.return_value = {"data": [], "results": []}
            return resp

        with patch("requests.sessions.Session.request", side_effect=_fake_http):
            res = ingestion.sync_user_recently_played_pipeline(self.user)

        self.assertEqual(res["status"], "success")
        self.assertFalse(any("/v1/audio-features" in u for u in called_urls))

    def test_t10_disconnect_after_fetch_before_ingest_writes_nothing(self):
        """Xác nhận disconnect sau fetch nhưng trước ingest không ghi lịch sử mới hay last_synced_at."""
        from unittest.mock import MagicMock
        from tracker.services.ingestion import sync_user_recently_played_pipeline

        def _fake_fetch_then_disconnect(method, url, *args, **kwargs):
            """Ngắt kết nối hồ sơ trong DB ngay trước khi pipeline ghi dữ liệu."""
            SpotifyProfile.objects.filter(pk=self.profile.pk).update(is_sync_active=False)
            resp = MagicMock(status_code=200, headers={})
            resp.json.return_value = SAMPLE_SPOTIFY_PAYLOAD
            return resp

        with patch("requests.sessions.Session.request", side_effect=_fake_fetch_then_disconnect):
            res = sync_user_recently_played_pipeline(self.user)

        self.assertEqual(res["status"], "skipped")
        self.assertEqual(ListeningHistory.objects.filter(user=self.user).count(), 0)
        self.profile.refresh_from_db()
        self.assertIsNone(self.profile.last_synced_at)

    def test_pipeline_invalidates_cache_when_quota_stops_artist_sync(self):
        """Xác nhận cache vẫn được xóa khi đã ingest lịch sử rồi gặp QUOTA_EXCEEDED ở bước ảnh nghệ sĩ."""
        from unittest.mock import MagicMock
        from tracker.services.ingestion import (
            SpotifyQuotaExceededError,
            sync_user_recently_played_pipeline,
        )

        self.track.features_synced = True
        self.track.save(update_fields=["features_synced"])

        def _fake_http(method, url, *args, **kwargs):
            """Trả recently-played thành công và trả 429 QUOTA_EXCEEDED khi lấy nghệ sĩ."""
            if "recently-played" in url:
                resp = MagicMock(status_code=200, headers={})
                resp.json.return_value = SAMPLE_SPOTIFY_PAYLOAD
                return resp
            resp_429 = MagicMock(status_code=429, headers={"Retry-After": "120"})
            resp_429.json.return_value = {"error": {"reason": "QUOTA_EXCEEDED"}}
            return resp_429

        with patch("requests.sessions.Session.request", side_effect=_fake_http), patch(
            "analytics.services.caching.invalidate_user_analytics_cache"
        ) as mock_invalidate:
            with self.assertRaises(SpotifyQuotaExceededError):
                sync_user_recently_played_pipeline(self.user)

        self.assertGreater(ListeningHistory.objects.filter(user=self.user).count(), 0)
        mock_invalidate.assert_called_once_with(self.user.id)
        self.profile.refresh_from_db()
        self.assertIsNone(self.profile.last_synced_at)

    def test_t12_quota_exceeded_vs_normal_rate_limit(self):
        """Xác nhận QUOTA_EXCEEDED dừng ngay không retry/sleep; 429 thường vẫn giữ Retry-After."""
        from io import StringIO
        from unittest.mock import MagicMock
        from django.core.management import call_command
        from tracker.services.ingestion import (
            SpotifyQuotaExceededError,
            fetch_artist_from_spotify_api,
            fetch_recently_played_from_api,
        )
        from tracker.tasks import sync_user_recently_played_task

        Artist.objects.create(spotify_id="art_contain_2", name="Contain Artist Two", image_url=None)

        quota_bodies = [
            {"error": {"reason": "QUOTA_EXCEEDED"}},
            {"reason": "QUOTA_EXCEEDED"},
            {"error": "QUOTA_EXCEEDED"},
        ]

        for body in quota_bodies:
            resp_429 = MagicMock(status_code=429, headers={"Retry-After": "120"})
            resp_429.json.return_value = body

            with patch("requests.sessions.Session.request", return_value=resp_429) as mock_req, patch(
                "tracker.services.ingestion.time.sleep"
            ) as mock_sleep:
                with self.assertRaises(SpotifyQuotaExceededError):
                    fetch_recently_played_from_api("tok", profile=self.profile)
                self.assertEqual(mock_req.call_count, 1)
                self.assertEqual(mock_sleep.call_count, 0)

            with patch("requests.sessions.Session.request", return_value=resp_429) as mock_req, patch(
                "tracker.services.ingestion.time.sleep"
            ) as mock_sleep:
                with self.assertRaises(SpotifyQuotaExceededError):
                    fetch_artist_from_spotify_api("tok", self.artist.spotify_id, profile=self.profile)
                self.assertEqual(mock_req.call_count, 1)
                self.assertEqual(mock_sleep.call_count, 0)

        # Vòng lặp nghệ sĩ trong service dừng ngay ở nghệ sĩ đầu tiên khi hết quota
        resp_quota = MagicMock(status_code=429, headers={"Retry-After": "30"})
        resp_quota.json.return_value = {"error": {"reason": "QUOTA_EXCEEDED"}}
        with patch("requests.sessions.Session.request", return_value=resp_quota) as mock_req, patch(
            "tracker.services.ingestion.time.sleep"
        ) as mock_sleep:
            with self.assertRaises(SpotifyQuotaExceededError):
                sync_artist_images_from_spotify(user=self.user, force=True)
            self.assertEqual(mock_req.call_count, 1)
            self.assertEqual(mock_sleep.call_count, 0)

        # Vòng lặp nghệ sĩ trong CLI dừng ngay ở nghệ sĩ đầu tiên khi hết quota
        with patch("requests.sessions.Session.request", return_value=resp_quota) as mock_req, patch(
            "tracker.management.commands.sync_spotify_artist_images.time.sleep"
        ) as mock_cli_sleep, patch("tracker.services.ingestion.time.sleep") as mock_svc_sleep:
            call_command("sync_spotify_artist_images", "--force", stdout=StringIO(), stderr=StringIO())
            self.assertEqual(mock_req.call_count, 1)
            self.assertEqual(mock_cli_sleep.call_count, 0)
            self.assertEqual(mock_svc_sleep.call_count, 0)

        # Task không retry khi hết quota
        with patch("requests.sessions.Session.request", return_value=resp_quota), patch.object(
            sync_user_recently_played_task, "retry", side_effect=AssertionError("Không được retry khi hết quota")
        ):
            task_res = sync_user_recently_played_task.apply(args=[self.user.id]).get()
        self.assertEqual(task_res["status"], "quota_exceeded")
        self.assertEqual(task_res["code"], "SPOTIFY_QUOTA_EXCEEDED")

        # ManualSyncView trả 429 đúng code
        with patch("requests.sessions.Session.request", return_value=resp_quota):
            api_resp = self.client.post("/api/tracker/sync/")
        self.assertEqual(api_resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(api_resp.json().get("code"), "SPOTIFY_QUOTA_EXCEEDED")

        # 429 thông thường và body không phải JSON vẫn giữ hành vi Retry-After
        resp_normal = MagicMock(status_code=429, headers={"Retry-After": "15"})
        resp_normal.json.return_value = {"error": {"message": "Too many requests"}}
        with patch("requests.sessions.Session.request", return_value=resp_normal):
            with self.assertRaises(RuntimeError) as ctx_normal:
                fetch_recently_played_from_api("tok", profile=self.profile)
            self.assertEqual(str(ctx_normal.exception), "SPOTIFY_RATE_LIMIT:15")

        resp_non_json = MagicMock(status_code=429, headers={"Retry-After": "7"})
        resp_non_json.json.side_effect = ValueError("not json")
        with patch("requests.sessions.Session.request", return_value=resp_non_json):
            with self.assertRaises(RuntimeError) as ctx_non_json:
                fetch_recently_played_from_api("tok", profile=self.profile)
            self.assertEqual(str(ctx_non_json.exception), "SPOTIFY_RATE_LIMIT:7")

        # 429 thường cho artist vẫn sleep và thử lại 1 lần
        resp_artist_ok = MagicMock(status_code=200, headers={})
        resp_artist_ok.json.return_value = {"id": self.artist.spotify_id, "images": []}
        with patch(
            "requests.sessions.Session.request", side_effect=[resp_non_json, resp_artist_ok]
        ) as mock_req, patch("tracker.services.ingestion.time.sleep") as mock_sleep:
            artist_data = fetch_artist_from_spotify_api("tok", self.artist.spotify_id, profile=self.profile)
        self.assertEqual(artist_data["id"], self.artist.spotify_id)
        self.assertEqual(mock_req.call_count, 2)
        mock_sleep.assert_called_once_with(7)

    def test_inactive_profile_fallback_removed_for_artist_image_sync(self):
        """Xác nhận service và CLI đồng bộ ảnh nghệ sĩ không fallback sang profile không active."""
        from io import StringIO
        from django.core.management import call_command

        SpotifyProfile.objects.filter(pk=self.profile.pk).update(is_sync_active=False)

        with patch("requests.sessions.Session.request") as mock_req:
            svc_res = sync_artist_images_from_spotify(user=None, force=True)
            err_buf = StringIO()
            call_command("sync_spotify_artist_images", "--force", stdout=StringIO(), stderr=err_buf)

        mock_req.assert_not_called()
        self.assertEqual(svc_res["updated_count"], 0)
        self.assertIn("error", svc_res)
        self.assertIn("Không tìm thấy", err_buf.getvalue())

