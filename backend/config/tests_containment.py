"""Kiểm thử cờ chặn đồng bộ Spotify (T1) và các luồng phải tiếp tục hoạt động (T14)."""

import os
import tempfile
from datetime import timedelta
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from config.containment import (
    build_celery_beat_schedule,
    is_spotify_containment_enabled,
    parse_spotify_containment_flag,
)
from users.models import SpotifyProfile
from users.services.encryption import encrypt_token


class ContainmentConfigTests(SimpleTestCase):
    """Kiểm thử phân tích cờ chặn, xử lý thiếu setting và lịch Celery Beat (T1)."""

    def test_t1_parse_flag_and_missing_setting_and_beat_schedule(self):
        """Xác nhận cờ mặc định bật khi thiếu/rỗng/gõ sai và chỉ tắt với false hoặc 0."""
        for raw_on in (None, "", "   ", "true", "True", "1", "yes", "flase", "off", 1, object()):
            self.assertTrue(
                parse_spotify_containment_flag(raw_on),
                f"Giá trị {raw_on!r} phải giữ cờ ở trạng thái bật.",
            )

        for raw_off in (False, "false", "False", "FALSE", " 0 ", "0", " false "):
            self.assertFalse(
                parse_spotify_containment_flag(raw_off),
                f"Giá trị {raw_off!r} phải tắt cờ tường minh.",
            )

        with override_settings():
            from django.conf import settings

            if hasattr(settings, "SPOTIFY_CONTAINMENT_ENABLED"):
                delattr(settings, "SPOTIFY_CONTAINMENT_ENABLED")
            self.assertTrue(is_spotify_containment_enabled())

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            self.assertTrue(is_spotify_containment_enabled())

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False):
            self.assertFalse(is_spotify_containment_enabled())

        self.assertEqual(build_celery_beat_schedule(True), {})
        enabled_schedule = build_celery_beat_schedule(False)
        self.assertIn("scrobble-active-users-every-15m", enabled_schedule)


class ContainmentAllowedFlowsTests(TestCase):
    """Kiểm thử toàn bộ luồng R8 và dọn dẹp tệp audio tạm vẫn hoạt động khi cờ bật (T14)."""

    def setUp(self):
        """Khởi tạo người dùng và hồ sơ Spotify mẫu để kiểm thử R8."""
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="r8_user", password="pw")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_r8_user",
            display_name="R8 Listener",
            email="r8@example.com",
            country="VN",
            encrypted_access_token=encrypt_token("r8_acc"),
            encrypted_refresh_token=encrypt_token("r8_ref"),
            token_expires_at=timezone.now() + timedelta(hours=1),
            is_sync_active=True,
        )

    def test_t14_r8_allowed_flows_and_temp_audio_cleanup_work_when_contained(self):
        """Xác nhận đăng nhập, callback, exchange, me, logout, disconnect, xóa phiên và finally dọn file."""
        from django.conf import settings
        from tracker.services.audio_dsp import extract_dsp_features_from_preview

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            # 1. Login
            login_resp = self.client.get("/api/users/spotify/login/")
            self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
            auth_url = login_resp.json()["auth_url"]
            state = parse_qs(urlparse(auth_url).query)["state"][0]

            # 2. Callback (không tạo thread sync)
            mock_token = MagicMock(status_code=200, headers={})
            mock_token.json.return_value = {
                "access_token": "r8_new_acc",
                "refresh_token": "r8_new_ref",
                "expires_in": 3600,
            }
            mock_me = MagicMock(status_code=200, headers={})
            mock_me.json.return_value = {
                "id": "sp_r8_user",
                "display_name": "R8 Listener",
                "images": [],
            }

            def _fake_http(method, url, *args, **kwargs):
                """Giả lập phản hồi /api/token và /v1/me tại biên requests."""
                if "api/token" in url:
                    return mock_token
                return mock_me

            with patch("requests.sessions.Session.request", side_effect=_fake_http), patch(
                "threading.Thread"
            ) as mock_thread:
                cb_resp = self.client.get(
                    f"/api/users/spotify/callback/?code=abc&state={state}",
                    HTTP_ACCEPT="text/html",
                )
            self.assertEqual(cb_resp.status_code, status.HTTP_302_FOUND)
            mock_thread.assert_not_called()
            exchange_code = parse_qs(urlparse(cb_resp["Location"]).query)["exchange_code"][0]

            # 3. Exchange code
            ex_resp = self.client.post(
                "/api/users/spotify/exchange/",
                {"exchange_code": exchange_code},
                format="json",
            )
            self.assertEqual(ex_resp.status_code, status.HTTP_200_OK)
            drf_token = ex_resp.json()["token"]
            self.client.credentials(HTTP_AUTHORIZATION=f"Token {drf_token}")

            # 4. /api/users/me/
            me_resp = self.client.get("/api/users/me/")
            self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(me_resp.json()["spotify_id"], "sp_r8_user")

            # 5. Xóa phiên trợ lý (POST và DELETE)
            clear_post = self.client.post(
                "/api/ai/assistant/session/clear/",
                {"session_id": "r8_sid"},
                format="json",
            )
            self.assertEqual(clear_post.status_code, status.HTTP_200_OK)
            clear_del = self.client.delete("/api/ai/assistant/session/clear/?session_id=r8_sid")
            self.assertEqual(clear_del.status_code, status.HTTP_200_OK)

            # 6. Disconnect
            disc_resp = self.client.post("/api/users/spotify/disconnect/")
            self.assertEqual(disc_resp.status_code, status.HTTP_200_OK)
            self.profile.refresh_from_db()
            self.assertFalse(self.profile.is_sync_active)
            self.assertEqual(self.profile.encrypted_access_token, "")
            self.assertEqual(self.profile.encrypted_refresh_token, "")

            # 7. Logout
            logout_resp = self.client.post("/api/users/logout/")
            self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        # 8. Khối finally trong extract_dsp_features_from_preview vẫn xóa file tạm khi cờ bật giữa chừng
        created_paths = []
        real_named_temp = tempfile.NamedTemporaryFile

        def _capture_temp(*args, **kwargs):
            """Lưu đường dẫn tệp tạm được tạo để xác nhận đã bị xóa ở khối finally."""
            tmp = real_named_temp(*args, **kwargs)
            created_paths.append(tmp.name)
            return tmp

        def _flip_flag_and_fail(path, **kwargs):
            """Bật cờ chặn giữa chừng và ném lỗi khi giải mã audio."""
            settings.SPOTIFY_CONTAINMENT_ENABLED = True
            raise RuntimeError("Lỗi giải mã thử nghiệm")

        fake_audio_resp = MagicMock(status_code=200, content=b"fake-audio-bytes")
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False), patch(
            "requests.sessions.Session.request", return_value=fake_audio_resp
        ), patch(
            "tracker.services.audio_dsp.tempfile.NamedTemporaryFile", side_effect=_capture_temp
        ), patch(
            "tracker.services.audio_dsp.load_audio_file", side_effect=_flip_flag_and_fail
        ):
            with self.assertRaises(RuntimeError):
                extract_dsp_features_from_preview("https://example.com/test.mp3")

        self.assertEqual(len(created_paths), 1)
        self.assertFalse(os.path.exists(created_paths[0]))
