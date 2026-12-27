from datetime import timedelta
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status

from .models import SpotifyProfile
from .serializers import SpotifyProfileSerializer
from .services.encryption import encrypt_token, decrypt_token
from .services.spotify_auth import REQUIRED_SCOPES

class EncryptionServiceTest(TestCase):
    def test_fernet_roundtrip(self):
        plain_token = "BQC_sample_secret_spotify_token_12345"
        cipher_text = encrypt_token(plain_token)
        self.assertNotEqual(plain_token, cipher_text)
        decrypted = decrypt_token(cipher_text)
        self.assertEqual(plain_token, decrypted)

    def test_empty_token(self):
        self.assertEqual(encrypt_token(""), "")
        self.assertEqual(decrypt_token(""), "")

class SpotifyProfileModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="test_spotify_user")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="spot_12345",
            display_name="Test User",
            email="test@example.com"
        )
        self.profile.set_tokens("access_token_abc", "refresh_token_xyz", expires_in=3600)
        self.profile.save()

    def test_token_getters_and_setters(self):
        self.assertEqual(self.profile.get_access_token(), "access_token_abc")
        self.assertEqual(self.profile.get_refresh_token(), "refresh_token_xyz")
        # Raw database values must be encrypted
        self.assertNotEqual(self.profile.encrypted_access_token, "access_token_abc")
        self.assertNotEqual(self.profile.encrypted_refresh_token, "refresh_token_xyz")

    def test_token_expiry_check(self):
        # Currently valid (3600s in future)
        self.assertFalse(self.profile.is_token_expired(buffer_seconds=300))
        # Simulated expired
        self.profile.token_expires_at = timezone.now() - timedelta(minutes=10)
        self.profile.save()
        self.assertTrue(self.profile.is_token_expired(buffer_seconds=300))

class SpotifyAuthAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="api_user")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="api_spot_999",
            display_name="API User",
            email="api@example.com"
        )
        self.profile.set_tokens("test_access", "test_refresh", 3600)
        self.profile.save()

    def test_spotify_login_endpoint(self):
        response = self.client.get('/api/users/spotify/login/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn('auth_url', data)
        self.assertIn('state', data)
        for scope in REQUIRED_SCOPES:
            self.assertIn(scope, data['auth_url'])

    def test_current_user_unauthorized(self):
        response = self.client.get('/api/users/me/')
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_current_user_authorized_sanitized(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/users/me/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['spotify_id'], "api_spot_999")
        self.assertEqual(data['display_name'], "API User")
        # Ensure zero leakage
        self.assertNotIn('encrypted_access_token', data)
        self.assertNotIn('encrypted_refresh_token', data)
        self.assertNotIn('access_token', data)
        self.assertNotIn('refresh_token', data)

    def test_serializer_fields(self):
        serializer = SpotifyProfileSerializer(self.profile)
        data = serializer.data
        self.assertIn('spotify_id', data)
        self.assertIn('display_name', data)
        self.assertNotIn('encrypted_access_token', data)
        self.assertNotIn('encrypted_refresh_token', data)

class UserTimezoneMiddlewareTest(TestCase):
    def setUp(self):
        from django.test import RequestFactory
        from .middleware import UserTimezoneMiddleware
        self.factory = RequestFactory()
        self.middleware = UserTimezoneMiddleware(lambda req: timezone.get_current_timezone_name())

    def test_custom_valid_timezone_header(self):
        req = self.factory.get('/api/users/me/', HTTP_X_TIMEZONE='America/New_York')
        tz_result = self.middleware(req)
        self.assertEqual(tz_result, 'America/New_York')

    def test_vietnam_timezone_header(self):
        req = self.factory.get('/api/users/me/', HTTP_X_TIMEZONE='Asia/Ho_Chi_Minh')
        tz_result = self.middleware(req)
        self.assertEqual(tz_result, 'Asia/Ho_Chi_Minh')

    def test_invalid_timezone_fallback(self):
        req = self.factory.get('/api/users/me/', HTTP_X_TIMEZONE='Invalid/Not_A_Timezone_123')
        tz_result = self.middleware(req)
        self.assertIn(tz_result, ['Asia/Ho_Chi_Minh', 'UTC'])


class Phase1AuthSecurityTests(TestCase):
    """Kiem thu bao mat OAuth state, exchange_code 1 lan, fail-closed /v1/me va is_staff."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()
        self.existing_user = User.objects.create_user(
            username="existing_victim", password="pw", is_staff=True
        )
        self.existing_profile = SpotifyProfile.objects.create(
            user=self.existing_user,
            spotify_id="victim_sp_id",
            display_name="Victim",
            encrypted_access_token=encrypt_token("acc"),
            encrypted_refresh_token=encrypt_token("ref"),
            token_expires_at=timezone.now() + timedelta(hours=1),
        )

    def _start_login_and_get_state(self):
        resp = self.client.get("/api/users/spotify/login/")
        self.assertIn(resp.status_code, (200, 302))
        if resp.status_code == 302:
            auth_url = resp["Location"]
        else:
            auth_url = resp.json()["auth_url"]
        from urllib.parse import urlparse, parse_qs
        state = parse_qs(urlparse(auth_url).query)["state"][0]
        return state

    def test_callback_rejects_invalid_state(self):
        resp = self.client.get("/api/users/spotify/callback/?code=testcode&state=bad_state_123")
        if resp.status_code == 302:
            self.assertIn("auth_error=", resp["Location"])
            self.assertNotIn("token=", resp["Location"])
        else:
            self.assertIn(resp.status_code, (400, 403))

    def test_callback_me_failure_does_not_fallback_to_existing_user(self):
        from unittest.mock import patch, MagicMock

        state = self._start_login_and_get_state()
        mock_me = MagicMock()
        mock_me.status_code = 500
        mock_me.text = "Spotify upstream failure"

        with patch("users.views.exchange_code_for_tokens", return_value={
            "access_token": "sp_acc",
            "refresh_token": "sp_ref",
            "expires_in": 3600,
        }), patch("requests.Session.get", return_value=mock_me):
            resp = self.client.get(f"/api/users/spotify/callback/?code=good_code&state={state}")

        if resp.status_code == 302:
            self.assertIn("auth_error=", resp["Location"])
            self.assertNotIn("exchange_code=", resp["Location"])
            self.assertNotIn("token=", resp["Location"])
        else:
            self.assertEqual(resp.status_code, 502)

    def test_exchange_code_one_time_flow_and_replay_rejected(self):
        from unittest.mock import patch, MagicMock
        from urllib.parse import urlparse, parse_qs

        state = self._start_login_and_get_state()
        mock_me = MagicMock()
        mock_me.status_code = 200
        mock_me.json.return_value = {
            "id": "new_oauth_sp_user",
            "display_name": "New OAuth Listener",
            "email": "new@example.com",
            "country": "VN",
            "images": [{"url": "https://example.com/avatar.jpg"}],
        }

        with patch("users.views.exchange_code_for_tokens", return_value={
            "access_token": "sp_acc_new",
            "refresh_token": "sp_ref_new",
            "expires_in": 3600,
        }), patch("requests.Session.get", return_value=mock_me), patch(
            "users.views._dispatch_initial_sync"
        ) as mock_dispatch:
            resp = self.client.get(
                f"/api/users/spotify/callback/?code=good_code&state={state}",
                HTTP_ACCEPT="text/html",
            )
        mock_dispatch.assert_called_once()

        self.assertEqual(resp.status_code, 302)
        location = resp["Location"]
        self.assertNotIn("token=", location)
        self.assertIn("exchange_code=", location)
        exchange_code = parse_qs(urlparse(location).query)["exchange_code"][0]

        # Exchange code first time -> 200 with DRF token & user
        ex_resp = self.client.post(
            "/api/users/spotify/exchange/",
            {"exchange_code": exchange_code},
            format="json",
        )
        self.assertEqual(ex_resp.status_code, 200)
        ex_data = ex_resp.json()
        self.assertIn("token", ex_data)
        self.assertIn("user", ex_data)
        self.assertFalse(ex_data["user"]["is_staff"])

        # Replay same exchange_code -> rejected
        replay_ex = self.client.post(
            "/api/users/spotify/exchange/",
            {"exchange_code": exchange_code},
            format="json",
        )
        self.assertEqual(replay_ex.status_code, 400)

        # Replay same OAuth state -> rejected
        replay_cb = self.client.get(f"/api/users/spotify/callback/?code=good_code&state={state}")
        if replay_cb.status_code == 302:
            self.assertIn("auth_error=", replay_cb["Location"])
        else:
            self.assertEqual(replay_cb.status_code, 400)

    def test_profile_serializer_exposes_is_staff_and_hides_tokens(self):
        from users.serializers import SpotifyProfileSerializer

        data = SpotifyProfileSerializer(self.existing_profile).data
        self.assertTrue(data["is_staff"])
        self.assertNotIn("encrypted_access_token", data)
        self.assertNotIn("encrypted_refresh_token", data)


class SpotifyContainmentUsersTests(TestCase):
    """Kiểm thử cờ chặn sync, conditional refresh token, scope và ẩn body lỗi OAuth."""

    def setUp(self):
        """Khởi tạo người dùng và hồ sơ Spotify mẫu cho các bài test users."""
        from django.core.cache import cache

        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="contain_user", password="pw")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_contain_user",
            display_name="Contain User",
            email="old@example.com",
            country="VN",
            encrypted_access_token=encrypt_token("old_acc"),
            encrypted_refresh_token=encrypt_token("old_ref"),
            token_expires_at=timezone.now() - timedelta(minutes=5),
            is_sync_active=True,
        )

    def test_t9_disconnect_during_refresh_does_not_overwrite_tokens(self):
        """Xác nhận disconnect trong lúc refresh đang chạy không bị ghi đè token trở lại DB."""
        from unittest.mock import MagicMock, patch
        from .services.spotify_auth import SpotifyAuthError, refresh_spotify_tokens

        def _fake_refresh_with_disconnect(*args, **kwargs):
            """Giả lập ngắt kết nối Spotify trong DB ngay khi yêu cầu refresh đang bay."""
            SpotifyProfile.objects.filter(pk=self.profile.pk).update(
                is_sync_active=False,
                encrypted_access_token="",
                encrypted_refresh_token="",
            )
            resp = MagicMock(status_code=200, headers={})
            resp.json.return_value = {
                "access_token": "rejected_new_acc",
                "refresh_token": "rejected_new_ref",
                "expires_in": 3600,
            }
            return resp

        with patch("requests.sessions.Session.request", side_effect=_fake_refresh_with_disconnect):
            with self.assertRaises(SpotifyAuthError):
                refresh_spotify_tokens(self.profile)

        db_profile = SpotifyProfile.objects.get(pk=self.profile.pk)
        self.assertFalse(db_profile.is_sync_active)
        self.assertEqual(db_profile.encrypted_access_token, "")
        self.assertEqual(db_profile.encrypted_refresh_token, "")
        self.assertNotEqual(self.profile.get_access_token(), "rejected_new_acc")
        self.assertNotEqual(self.profile.get_refresh_token(), "rejected_new_ref")

    def test_t3_oauth_callback_succeeds_without_spawning_thread(self):
        """Xác nhận callback OAuth vẫn thành công và không tạo thread khi cờ chặn bật."""
        from unittest.mock import MagicMock, patch
        from urllib.parse import parse_qs, urlparse
        from django.test import override_settings
        from .views import _dispatch_initial_sync

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            login_resp = self.client.get("/api/users/spotify/login/")
            state = parse_qs(urlparse(login_resp.json()["auth_url"]).query)["state"][0]

            mock_token = MagicMock(status_code=200, headers={})
            mock_token.json.return_value = {
                "access_token": "t3_acc",
                "refresh_token": "t3_ref",
                "expires_in": 3600,
            }
            mock_me = MagicMock(status_code=200, headers={})
            mock_me.json.return_value = {"id": "sp_contain_user", "display_name": "Contain User"}

            def _fake_http(method, url, *args, **kwargs):
                """Giả lập phản hồi /api/token và /v1/me cho callback T3."""
                if "api/token" in url:
                    return mock_token
                return mock_me

            with patch("requests.sessions.Session.request", side_effect=_fake_http), patch(
                "threading.Thread"
            ) as mock_thread:
                cb_resp = self.client.get(
                    f"/api/users/spotify/callback/?code=good_code&state={state}",
                    HTTP_ACCEPT="text/html",
                )
                direct_res = _dispatch_initial_sync(self.user)

        self.assertEqual(cb_resp.status_code, status.HTTP_302_FOUND)
        self.assertIn("exchange_code=", cb_resp["Location"])
        self.assertIsNone(direct_res)
        mock_thread.assert_not_called()

    def test_t6_refresh_spotify_tokens_blocked_when_contained(self):
        """Xác nhận refresh_spotify_tokens ném SpotifyContainmentError và 0 request khi cờ bật."""
        from unittest.mock import patch
        from django.test import override_settings
        from config.containment import SpotifyContainmentError
        from .services.spotify_auth import refresh_spotify_tokens

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "requests.sessions.Session.request"
        ) as mock_req:
            with self.assertRaises(SpotifyContainmentError):
                refresh_spotify_tokens(self.profile)

        mock_req.assert_not_called()

    def test_t11_normal_refresh_and_concurrent_refresh_handling(self):
        """Xác nhận refresh bình thường cập nhật token và xử lý đúng tiến trình khác vừa refresh xong."""
        from unittest.mock import MagicMock, patch
        from .services.spotify_auth import refresh_spotify_tokens

        old_updated_at = self.profile.updated_at - timedelta(hours=1)
        SpotifyProfile.objects.filter(pk=self.profile.pk).update(updated_at=old_updated_at)

        mock_ok = MagicMock(status_code=200, headers={})
        mock_ok.json.return_value = {
            "access_token": "fresh_acc_1",
            "refresh_token": "fresh_ref_1",
            "expires_in": 3600,
        }
        with patch("requests.sessions.Session.request", return_value=mock_ok):
            returned = refresh_spotify_tokens(self.profile)

        self.assertEqual(returned, "fresh_acc_1")
        db_prof = SpotifyProfile.objects.get(pk=self.profile.pk)
        self.assertEqual(db_prof.get_access_token(), "fresh_acc_1")
        self.assertEqual(db_prof.get_refresh_token(), "fresh_ref_1")
        self.assertGreater(db_prof.updated_at, old_updated_at)

        # Mô phỏng tiến trình khác đã refresh trước khi lệnh UPDATE của ta chạy
        def _concurrent_refresh(*args, **kwargs):
            """Cập nhật token mới từ tiến trình khác trong lúc request POST đang chạy."""
            SpotifyProfile.objects.filter(pk=self.profile.pk).update(
                encrypted_access_token=encrypt_token("winner_acc"),
                encrypted_refresh_token=encrypt_token("winner_ref"),
                is_sync_active=True,
                updated_at=timezone.now(),
            )
            resp = MagicMock(status_code=200, headers={})
            resp.json.return_value = {
                "access_token": "loser_acc",
                "refresh_token": "loser_ref",
                "expires_in": 3600,
            }
            return resp

        with patch("requests.sessions.Session.request", side_effect=_concurrent_refresh):
            winner_token = refresh_spotify_tokens(self.profile)

        self.assertEqual(winner_token, "winner_acc")
        self.assertEqual(self.profile.get_access_token(), "winner_acc")
        db_after = SpotifyProfile.objects.get(pk=self.profile.pk)
        self.assertEqual(db_after.get_access_token(), "winner_acc")
        self.assertEqual(db_after.get_refresh_token(), "winner_ref")

    def test_refresh_missing_access_token_and_deleted_profile_errors(self):
        """Xác nhận thiếu access_token ở 200 hoặc profile đã xóa đều ném SpotifyAuthError."""
        from unittest.mock import MagicMock, patch
        from .services.spotify_auth import (
            SpotifyAuthError,
            get_valid_access_token,
            refresh_spotify_tokens,
        )

        old_cipher = self.profile.encrypted_access_token
        resp_missing = MagicMock(status_code=200, headers={})
        resp_missing.json.return_value = {"refresh_token": "new_ref", "expires_in": 3600}

        with patch("requests.sessions.Session.request", return_value=resp_missing):
            with self.assertRaises(SpotifyAuthError):
                refresh_spotify_tokens(self.profile)

        db_prof = SpotifyProfile.objects.get(pk=self.profile.pk)
        self.assertEqual(db_prof.encrypted_access_token, old_cipher)

        # Profile đã bị xóa khỏi DB -> get_valid_access_token ném SpotifyAuthError, không lộ DoesNotExist
        deleted_ref = SpotifyProfile.objects.get(pk=self.profile.pk)
        SpotifyProfile.objects.filter(pk=self.profile.pk).delete()
        with self.assertRaises(SpotifyAuthError):
            get_valid_access_token(deleted_ref)

    def test_t13_scopes_callback_preserves_fields_and_user_agent(self):
        """Xác nhận chỉ còn 1 scope, callback giữ email/country cũ và User-Agent là MusicTrack/1.0."""
        from unittest.mock import MagicMock, patch
        from urllib.parse import parse_qs, urlparse
        from .services.spotify_auth import get_spotify_session

        self.assertEqual(REQUIRED_SCOPES, ["user-read-recently-played"])
        session = get_spotify_session()
        ua = session.headers.get("User-Agent", "")
        self.assertEqual(ua, "MusicTrack/1.0")
        self.assertNotIn("Mozilla", ua)

        login_resp = self.client.get("/api/users/spotify/login/")
        parsed_query = parse_qs(urlparse(login_resp.json()["auth_url"]).query)
        self.assertEqual(parsed_query["scope"], ["user-read-recently-played"])
        state = parsed_query["state"][0]

        mock_token = MagicMock(status_code=200, headers={})
        mock_token.json.return_value = {
            "access_token": "t13_acc",
            "refresh_token": "t13_ref",
            "expires_in": 3600,
        }
        mock_me = MagicMock(status_code=200, headers={})
        mock_me.json.return_value = {
            "id": "sp_contain_user",
            "display_name": "Updated Name",
        }

        def _fake_http(method, url, *args, **kwargs):
            """Giả lập /api/token và /v1/me thiếu email/country."""
            if "api/token" in url:
                return mock_token
            return mock_me

        with patch("requests.sessions.Session.request", side_effect=_fake_http), patch(
            "users.views._dispatch_initial_sync"
        ):
            cb_resp = self.client.get(
                f"/api/users/spotify/callback/?code=good_code&state={state}",
                HTTP_ACCEPT="application/json",
            )

        self.assertEqual(cb_resp.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.email, "old@example.com")
        self.assertEqual(self.profile.country, "VN")
        self.assertEqual(self.profile.display_name, "Updated Name")

    def test_oauth_errors_never_leak_response_body_and_preserve_timeout_message(self):
        """Xác nhận body lỗi Spotify không lọt vào log hay response và giữ nguyên thông báo timeout."""
        from unittest.mock import MagicMock, patch
        from urllib.parse import parse_qs, unquote, urlparse
        import requests

        marker = "SECRET_SPOTIFY_BODY_MARKER_987654"

        def _get_state():
            """Lấy OAuth state mới hợp lệ từ endpoint login."""
            r = self.client.get("/api/users/spotify/login/")
            return parse_qs(urlparse(r.json()["auth_url"]).query)["state"][0]

        # 1. Lỗi /api/token (status 400 có body đánh dấu)
        bad_token_resp = MagicMock(status_code=400, text=marker, headers={})
        with patch("requests.sessions.Session.request", return_value=bad_token_resp), self.assertLogs(
            "users.views", level="ERROR"
        ) as token_logs:
            res_token = self.client.get(f"/api/users/spotify/callback/?code=c1&state={_get_state()}")
        self.assertEqual(res_token.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertNotIn(marker, res_token.content.decode("utf-8"))
        self.assertNotIn(marker, "\n".join(token_logs.output))

        # 2. Lỗi /v1/me (status 502 có body đánh dấu)
        ok_token_resp = MagicMock(status_code=200, headers={})
        ok_token_resp.json.return_value = {"access_token": "acc_ok", "refresh_token": "ref_ok", "expires_in": 3600}
        bad_me_resp = MagicMock(status_code=500, text=marker, headers={})

        def _fake_me_fail(method, url, *args, **kwargs):
            """Giả lập /api/token thành công và /v1/me lỗi có chuỗi đánh dấu."""
            if "api/token" in url:
                return ok_token_resp
            return bad_me_resp

        with patch("requests.sessions.Session.request", side_effect=_fake_me_fail), self.assertLogs(
            "users.views", level="WARNING"
        ) as me_logs:
            res_me = self.client.get(f"/api/users/spotify/callback/?code=c2&state={_get_state()}")
        self.assertEqual(res_me.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertNotIn(marker, res_me.content.decode("utf-8"))
        self.assertNotIn(marker, "\n".join(me_logs.output))

        # 3. Timeout trên trình duyệt vẫn trả thông báo thân thiện
        with patch(
            "requests.sessions.Session.request",
            side_effect=requests.exceptions.ConnectTimeout("timed out"),
        ), self.assertLogs("users.views", level="ERROR"):
            res_timeout = self.client.get(
                f"/api/users/spotify/callback/?code=c3&state={_get_state()}",
                HTTP_ACCEPT="text/html",
            )
        self.assertEqual(res_timeout.status_code, status.HTTP_302_FOUND)
        self.assertIn("qua thoi gian", unquote(res_timeout["Location"]))

