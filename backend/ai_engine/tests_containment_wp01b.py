"""Kiểm thử cờ chặn SPC-WP01 lát 1b: API, service, LLM egress, RAG, memory và bất biến."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from ai_engine.models import AIMusicPersona
from config.containment import SPOTIFY_CONTAINMENT_CODE, SpotifyContainmentError
from tracker.models import Artist, ListeningHistory, Track
from users.models import SpotifyProfile
from users.services.encryption import encrypt_token


def _fake_llm_env(**overrides):
    """Tạo từ điển override_settings chứa API key và base URL giả cho phép đối chứng LLM."""
    base = {
        "AI_PROVIDER": "openai_compatible",
        "LLM_BASE_URL": "https://mock-llm.invalid/v1",
        "LLM_API_KEY": "mock-llm-key",
        "LLM_MODEL": "mock-model-primary",
        "LLM_MODEL_BACKUP": "mock-model-backup",
        "GROQ_API_KEY": "mock-groq-key",
        "AI_MODEL_GROQ": "mock-groq-primary",
        "AI_MODEL_GROQ_BACKUP": "mock-groq-backup",
        "GEMINI_API_KEY": "mock-gemini-key",
        "AI_MODEL_GEMINI": "mock-gemini-model",
    }
    base.update(overrides)
    return base


def _make_fake_openai_response(content: str = '{"persona_title":"Test"}'):
    """Tạo phản hồi httpx giả cho OpenAICompatibleClient."""
    resp = MagicMock(status_code=200)
    resp.json.return_value = {
        "choices": [
            {"message": {"role": "assistant", "content": content, "tool_calls": []}}
        ]
    }
    return resp


def _make_fake_groq_client(content: str = '{"persona_title":"Test"}'):
    """Tạo Groq client giả trả về nội dung JSON hợp lệ."""
    msg = SimpleNamespace(role="assistant", content=content, tool_calls=[])
    completion = SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    client = MagicMock()
    client.chat.completions.create.return_value = completion
    return client


def _make_fake_gemini_client(content: str = '{"persona_title":"Test"}'):
    """Tạo google.genai client giả trả về text JSON hợp lệ."""
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(text=content)
    return client


def _make_fake_rag_service_stores():
    """Tạo cặp ChromaStore và BM25Store giả để không bao giờ đụng backend/ai_engine/data/."""
    chroma = MagicMock()
    chroma.count.return_value = 0
    chroma.search_dense.return_value = []
    bm25 = MagicMock()
    bm25.count.return_value = 0
    bm25.search_sparse.return_value = []
    return chroma, bm25


def _make_valid_persona_json() -> str:
    """Trả về chuỗi JSON persona hợp lệ cho kiểm thử luồng LLM."""
    return (
        '{"persona_title":"Listener","tagline":"Test",'
        '"vibe_summary":"Tom tat","mood_distribution":{"energetic":50,"melancholic":25,"focused":25},'
        '"recommended_listening_time":"20:00 - 22:00","ai_advice":"Giu nhip nghe"}'
    )


class WP01bEndpointContainmentTests(TestCase):
    """Kiểm thử chặn tự động đủ 18 route analytics và ai_engine (T1)."""

    def setUp(self):
        """Khởi tạo người dùng thường, staff và dữ liệu mẫu cô lập."""
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="wp01b_user", password="pw")
        self.staff = User.objects.create_user(
            username="wp01b_staff", password="pw", is_staff=True
        )
        self.artist = Artist.objects.create(spotify_id="wp01b_art", name="WP01b Artist")
        self.track = Track.objects.create(
            spotify_id="wp01b_trk",
            name="WP01b Track",
            duration_ms=200000,
            danceability=0.7,
            energy=0.8,
            valence=0.6,
            acousticness=0.2,
            tempo=120.0,
            features_synced=True,
        )
        self.track.artists.add(self.artist)
        ListeningHistory.objects.create(
            user=self.user, track=self.track, played_at=timezone.now()
        )
        SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_wp01b_user",
            display_name="WP01b User",
            encrypted_access_token=encrypt_token("acc"),
            encrypted_refresh_token=encrypt_token("ref"),
            token_expires_at=timezone.now() + timedelta(hours=1),
            is_sync_active=True,
        )

    def test_t1_all_18_analytics_and_ai_endpoints_return_503(self):
        """Duyệt động urlpatterns của analytics và ai_engine, khẳng định đúng 18 route trả 503."""
        from analytics import urls as analytics_urls
        from ai_engine import urls as ai_urls

        allowlist = {"assistant/session/clear/"}
        blocked_routes = []
        for prefix, mod in (("/api/analytics/", analytics_urls), ("/api/ai/", ai_urls)):
            for pattern in mod.urlpatterns:
                rel = str(pattern.pattern)
                if rel in allowlist:
                    continue
                blocked_routes.append((prefix + rel, pattern.callback.view_class))

        self.assertEqual(
            len(blocked_routes),
            18,
            f"Phải có đúng 18 route bị chặn, thực tế: {len(blocked_routes)}",
        )

        self.client.force_authenticate(user=self.staff)
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            for route, view_cls in blocked_routes:
                with self.subTest(route=route):
                    method = "post" if hasattr(view_cls, "post") else "get"
                    resp = getattr(self.client, method)(route, {}, format="json")
                    self.assertEqual(
                        resp.status_code,
                        status.HTTP_503_SERVICE_UNAVAILABLE,
                        f"Route {route} phải trả 503 khi cờ bật.",
                    )
                    payload = resp.json()
                    self.assertEqual(payload.get("code"), SPOTIFY_CONTAINMENT_CODE)
                    self.assertTrue(payload.get("error"))


class WP01bLLMEgressContainmentTests(TestCase):
    """Kiểm thử trực tiếp từng hàm gọi LLM tầng thấp ở R4 kèm đối chứng cờ tắt/bật (T6)."""

    def setUp(self):
        """Khởi tạo user và khoảng thời gian mẫu cho kiểm thử LLM egress."""
        cache.clear()
        self.user = User.objects.create_user(username="wp01b_llm_user", password="pw")
        self.start_dt = timezone.now() - timedelta(days=7)
        self.end_dt = timezone.now()

    def test_t6_all_llm_paths_blocked_with_flag_off_control(self):
        """Kiểm tra trực tiếp từng hàm R4, mỗi đường có đối chứng cờ tắt gọi mock và cờ bật 0 lần."""
        from ai_engine.services import ai_persona
        from ai_engine.services.assistant.artist_tools import try_extract_artist_params_with_llm
        from ai_engine.services.assistant.service import HybridAssistantService
        from ai_engine.services.facts_agent.agent import _execute_groq_react_loop
        from ai_engine.services.llm_client import OpenAICompatibleClient, OpenAICompatibleConfig
        from ai_engine.services.rag.service import CodebaseRAGService

        sample_ctx = {"top_artists": ["Artist A"], "audio_features_summary": {}}
        sample_msgs = [{"role": "user", "content": "Xin chào"}]
        persona_json = _make_valid_persona_json()
        artist_json = '{"artist_name": "Artist A", "start_date": "2026-10-01", "end_date": "2026-10-31"}'
        facts_json = (
            '{"facts":[{"id":"f1","category":"milestone","badge":"Test",'
            '"title":"T","description":"Bạn nghe nhạc","metric_highlight":"5 lượt","evidence":"e"}]}'
        )
        fake_cfg = OpenAICompatibleConfig(
            base_url="https://mock-llm.invalid/v1",
            api_key="mock-key",
            model="mock-model",
        )
        assistant = HybridAssistantService()
        chroma_fake, bm25_fake = _make_fake_rag_service_stores()
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False):
            rag_svc = CodebaseRAGService(chroma_store=chroma_fake, bm25_store=bm25_fake)

        def _make_httpx_mock(text: str):
            """Tạo patch target mock httpx.Client.post trả nội dung chỉ định."""
            mock_cls = MagicMock()
            mock_cls.return_value.__enter__.return_value.post.return_value = _make_fake_openai_response(text)
            return mock_cls

        cases = [
            (
                "llm_client._post_payload",
                lambda: OpenAICompatibleClient(fake_cfg)._post_payload({"model": "m", "messages": []}),
                lambda: patch("ai_engine.services.llm_client.httpx.Client", _make_httpx_mock("ok")),
                lambda m: m.return_value.__enter__.return_value.post,
                {},
            ),
            (
                "ai_persona.call_openai_compatible_inference",
                lambda: ai_persona.call_openai_compatible_inference(sample_ctx),
                lambda: patch("ai_engine.services.llm_client.httpx.Client", _make_httpx_mock(persona_json)),
                lambda m: m.return_value.__enter__.return_value.post,
                {"AI_PROVIDER": "openai_compatible"},
            ),
            (
                "ai_persona.call_groq_inference",
                lambda: ai_persona.call_groq_inference(sample_ctx),
                lambda: patch("groq.Groq", return_value=_make_fake_groq_client(persona_json)),
                lambda m: m,
                {"AI_PROVIDER": "groq"},
            ),
            (
                "ai_persona.call_gemini_inference",
                lambda: ai_persona.call_gemini_inference(sample_ctx),
                lambda: patch("google.genai.Client", return_value=_make_fake_gemini_client(persona_json)),
                lambda m: m,
                {"AI_PROVIDER": "gemini"},
            ),
            (
                "facts_agent._execute_groq_react_loop",
                lambda: _execute_groq_react_loop(
                    _make_fake_groq_client(facts_json),
                    "mock-groq-primary",
                    self.user,
                    self.start_dt,
                    self.end_dt,
                    "tuần này",
                ),
                None,
                None,
                {"AI_PROVIDER": "groq"},
            ),
            (
                "assistant._try_openai_compatible_music",
                lambda: assistant._try_openai_compatible_music(sample_msgs),
                lambda: patch("ai_engine.services.llm_client.httpx.Client", _make_httpx_mock("Trả lời")),
                lambda m: m.return_value.__enter__.return_value.post,
                {"AI_PROVIDER": "openai_compatible"},
            ),
            (
                "assistant._try_groq_music",
                lambda: assistant._try_groq_music(sample_msgs),
                lambda: patch("groq.Groq", return_value=_make_fake_groq_client("Trả lời")),
                lambda m: m,
                {"AI_PROVIDER": "groq"},
            ),
            (
                "assistant._try_gemini_music",
                lambda: assistant._try_gemini_music("payload"),
                lambda: patch("google.genai.Client", return_value=_make_fake_gemini_client("Trả lời")),
                lambda m: m,
                {"AI_PROVIDER": "gemini"},
            ),
            (
                "artist_tools.try_extract_artist_params_with_llm[openai_compatible]",
                lambda: try_extract_artist_params_with_llm("tháng 10 năm 2026", "2026-12-27"),
                lambda: patch("ai_engine.services.llm_client.httpx.Client", _make_httpx_mock(artist_json)),
                lambda m: m.return_value.__enter__.return_value.post,
                {"AI_PROVIDER": "openai_compatible", "GROQ_API_KEY": ""},
            ),
            (
                "artist_tools.try_extract_artist_params_with_llm[groq]",
                lambda: try_extract_artist_params_with_llm("tháng 10 năm 2026", "2026-12-27"),
                lambda: patch("groq.Groq", return_value=_make_fake_groq_client(artist_json)),
                lambda m: m,
                {"AI_PROVIDER": "groq", "LLM_BASE_URL": "", "LLM_MODEL": ""},
            ),
            (
                "rag._try_openai_compatible",
                lambda: rag_svc._try_openai_compatible(sample_msgs),
                lambda: patch("ai_engine.services.llm_client.httpx.Client", _make_httpx_mock("Đáp án RAG")),
                lambda m: m.return_value.__enter__.return_value.post,
                {"AI_PROVIDER": "openai_compatible"},
            ),
            (
                "rag._try_groq",
                lambda: rag_svc._try_groq(sample_msgs),
                lambda: patch("groq.Groq", return_value=_make_fake_groq_client("Đáp án RAG")),
                lambda m: m,
                {"AI_PROVIDER": "groq"},
            ),
            (
                "rag._try_gemini",
                lambda: rag_svc._try_gemini(sample_msgs),
                lambda: patch("google.genai.Client", return_value=_make_fake_gemini_client("Đáp án RAG")),
                lambda m: m,
                {"AI_PROVIDER": "gemini"},
            ),
        ]

        for name, invoke, patch_factory, call_getter, extra_env in cases:
            with self.subTest(path=name):
                if name == "facts_agent._execute_groq_react_loop":
                    off_client = _make_fake_groq_client(facts_json)
                    with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False, **extra_env)):
                        _execute_groq_react_loop(
                            off_client, "mock-groq-primary", self.user, self.start_dt, self.end_dt, "tuần này"
                        )
                    self.assertGreaterEqual(off_client.chat.completions.create.call_count, 1)

                    on_client = _make_fake_groq_client(facts_json)
                    with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=True, **extra_env)):
                        with self.assertRaises(SpotifyContainmentError):
                            _execute_groq_react_loop(
                                on_client, "mock-groq-primary", self.user, self.start_dt, self.end_dt, "tuần này"
                            )
                    self.assertEqual(on_client.chat.completions.create.call_count, 0)
                    continue

                # Đối chứng cờ tắt -> mock phải được gọi ít nhất 1 lần
                with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False, **extra_env)):
                    with patch_factory() as mock_off:
                        invoke()
                        self.assertGreaterEqual(
                            call_getter(mock_off).call_count,
                            1,
                            f"Cờ tắt nhưng mock không được gọi cho {name}.",
                        )

                # Cờ bật -> ném SpotifyContainmentError và mock gọi 0 lần
                with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=True, **extra_env)):
                    with patch_factory() as mock_on:
                        with self.assertRaises(SpotifyContainmentError):
                            invoke()
                        self.assertEqual(
                            call_getter(mock_on).call_count,
                            0,
                            f"Cờ bật nhưng mock vẫn bị gọi cho {name}.",
                        )


class WP01bNoSwallowContainmentTests(TestCase):
    """Kiểm thử SpotifyContainmentError không bị nuốt khi cờ bật sẵn hoặc bật giữa chừng (T7)."""

    def setUp(self):
        """Khởi tạo user, lịch sử mẫu và API client."""
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="wp01b_swallow", password="pw")
        self.client.force_authenticate(user=self.user)
        self.start_dt = timezone.now() - timedelta(days=7)
        self.end_dt = timezone.now()

    def test_t7_containment_error_never_swallowed_into_fallback_or_writes(self):
        """Xác nhận cờ bật giữa chừng không bị nuốt vào heuristic, fallback hay ghi DB/cache."""
        from ai_engine.services import ai_persona
        from ai_engine.services.assistant.service import HybridAssistantService
        from ai_engine.services.assistant.session_store import get_session_state
        from ai_engine.services.assistant.website_support import query_website_support
        from ai_engine.services.facts_agent import get_or_generate_music_facts
        from ai_engine.services.facts_agent.agent import run_music_facts_agent

        def _flip_on_and_raise(*args, **kwargs):
            """Bật cờ chặn giữa chừng và ném SpotifyContainmentError."""
            settings.SPOTIFY_CONTAINMENT_ENABLED = True
            raise SpotifyContainmentError()

        # 1. generate_and_save_persona: cờ tắt lúc vào, bật trong provider runner
        with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False)), patch(
            "ai_engine.services.ai_persona.extract_user_music_context", return_value={"top_artists": []}
        ), patch(
            "ai_engine.services.ai_persona.call_openai_compatible_inference", side_effect=_flip_on_and_raise
        ), patch(
            "ai_engine.services.ai_persona.generate_heuristic_persona"
        ) as mock_h_persona:
            with self.assertRaises(SpotifyContainmentError):
                ai_persona.generate_and_save_persona(self.user, period_type="monthly")
            mock_h_persona.assert_not_called()
        self.assertEqual(AIMusicPersona.objects.count(), 0)

        # 2. run_music_facts_agent và get_or_generate_music_facts: không gọi backup, heuristic, không ghi cache
        with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False, AI_PROVIDER="groq")), patch(
            "ai_engine.services.facts_agent.agent._execute_groq_react_loop", side_effect=_flip_on_and_raise
        ) as mock_loop, patch(
            "ai_engine.services.facts_agent.agent.generate_heuristic_facts"
        ) as mock_h_facts:
            with self.assertRaises(SpotifyContainmentError):
                run_music_facts_agent(self.user, self.start_dt, self.end_dt)
            self.assertEqual(mock_loop.call_count, 1)
            mock_h_facts.assert_not_called()

        facts_cache_key = f"user_music_facts:{self.user.id}:week"
        cache.delete(facts_cache_key)
        with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False, AI_PROVIDER="groq")), patch(
            "ai_engine.services.facts_agent.agent._execute_groq_react_loop", side_effect=_flip_on_and_raise
        ), patch("ai_engine.services.facts_agent.generate_heuristic_facts") as mock_h_facts:
            with self.assertRaises(SpotifyContainmentError):
                get_or_generate_music_facts(self.user, period_key="week", allow_ai_generation=True)
            mock_h_facts.assert_not_called()
        self.assertIsNone(cache.get(facts_cache_key))

        # 3. query_website_support: không trả câu "tạm thời gián đoạn"
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False), patch(
            "ai_engine.services.assistant.website_support.get_rag_service", side_effect=_flip_on_and_raise
        ):
            with self.assertRaises(SpotifyContainmentError):
                query_website_support("Cách đồng bộ Spotify?", is_staff=False)

        # 4. HybridAssistantService.handle_query: không trả fallback, không ghi bộ nhớ
        svc = HybridAssistantService()
        fake_bundle = {
            "aggregates": {"summary": {"total_plays": 0}},
            "scope": SimpleNamespace(label="Tuần này"),
            "tools_used": [],
            "evidence": [],
            "memory_baseline_ops": [{"action": "set", "field": "active_artist", "value": "A"}],
        }
        with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False)), patch(
            "ai_engine.services.assistant.service.collect_music_insights_bundle", return_value=fake_bundle
        ), patch(
            "ai_engine.services.llm_client.httpx.Client", side_effect=_flip_on_and_raise
        ), patch(
            "ai_engine.services.assistant.service.append_domain_turn"
        ) as mock_append, patch(
            "ai_engine.services.assistant.service.tool_update_session_memory"
        ) as mock_mem_upd:
            with self.assertRaises(SpotifyContainmentError):
                svc.handle_query(self.user, "Tuần này tôi nghe gì?", mode="music_insights", session_id="t7_sid")
            mock_append.assert_not_called()
            mock_mem_upd.assert_not_called()
        self.assertEqual(get_session_state(self.user.id, "t7_sid")["music_total_turns"], 0)

        # 5. HybridAssistantQueryView: trả HTTP 503, không phải HTTP 500
        fake_assistant = MagicMock()
        fake_assistant.handle_query.side_effect = _flip_on_and_raise
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False), patch(
            "ai_engine.views.get_assistant_service", return_value=fake_assistant
        ):
            resp = self.client.post(
                "/api/ai/assistant/query/",
                {"query": "Xin chào", "mode": "music_insights", "session_id": "t7_api"},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(resp.json().get("code"), SPOTIFY_CONTAINMENT_CODE)


class WP01bRAGContainmentTests(TestCase):
    """Kiểm thử RAG không khởi tạo store, không truy vấn và không lập chỉ mục khi cờ bật (T9)."""

    def test_t9_rag_never_initializes_stores_or_indexes_when_contained(self):
        """Xác nhận cả singleton rỗng lẫn singleton có sẵn đều bị chặn và khôi phục singleton."""
        from ai_engine.services.rag import service as rag_service_mod
        from ai_engine.services.rag.tools.search_codebase import search_codebase

        orig_singleton = rag_service_mod._service_singleton
        self.addCleanup(setattr, rag_service_mod, "_service_singleton", orig_singleton)

        # Trường hợp A: singleton rỗng + cờ bật
        rag_service_mod._service_singleton = None
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "ai_engine.services.rag.service.ChromaStore"
        ) as mock_chroma, patch(
            "ai_engine.services.rag.service.BM25Store"
        ) as mock_bm25, patch(
            "ai_engine.services.rag.service.IngestionPipeline.run"
        ) as mock_pipe:
            with self.assertRaises(SpotifyContainmentError):
                rag_service_mod.get_rag_service()
            with self.assertRaises(SpotifyContainmentError):
                rag_service_mod.CodebaseRAGService()
            with self.assertRaises(SpotifyContainmentError):
                search_codebase("knn")
            mock_chroma.assert_not_called()
            mock_bm25.assert_not_called()
            mock_pipe.assert_not_called()

        # Trường hợp B: singleton đã tạo sẵn khi cờ tắt (chỉ mục rỗng), sau đó bật cờ
        chroma_fake, bm25_fake = _make_fake_rag_service_stores()
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False):
            existing_svc = rag_service_mod.CodebaseRAGService(
                chroma_store=chroma_fake, bm25_store=bm25_fake
            )
        rag_service_mod._service_singleton = existing_svc

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "ai_engine.services.rag.service.IngestionPipeline.run"
        ) as mock_pipe:
            with self.assertRaises(SpotifyContainmentError):
                rag_service_mod.get_rag_service()
            with self.assertRaises(SpotifyContainmentError):
                existing_svc.query("kiến trúc hệ thống")
            with self.assertRaises(SpotifyContainmentError):
                existing_svc.index_codebase(force=True)
            with self.assertRaises(SpotifyContainmentError):
                existing_svc.ensure_indexed()
            mock_pipe.assert_not_called()

    def test_t10_run_eval_exits_immediately_without_rag_service(self):
        """Xác nhận run_eval.main thoát ngay khi cờ bật, không gọi EvaluationRunner hay get_rag_service."""
        from io import StringIO
        from contextlib import redirect_stdout
        from ai_engine.evals import run_eval

        buf = StringIO()
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True), patch(
            "ai_engine.evals.run_eval.EvaluationRunner"
        ) as mock_runner, patch(
            "ai_engine.services.rag.service.get_rag_service"
        ) as mock_get_rag, redirect_stdout(buf):
            run_eval.main()

        self.assertIn("tạm ngưng", buf.getvalue())
        mock_runner.assert_not_called()
        mock_get_rag.assert_not_called()


class WP01bAuthCacheValidationTests(TestCase):
    """Kiểm thử thứ tự 401/403/503, cache có đối chứng và validation/cooldown (T2, T3, T4)."""

    def setUp(self):
        """Khởi tạo user thường, staff và dữ liệu mẫu."""
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="wp01b_acv_user", password="pw")
        self.staff = User.objects.create_user(
            username="wp01b_acv_staff", password="pw", is_staff=True
        )
        self.track = Track.objects.create(
            spotify_id="wp01b_acv_trk",
            name="ACV Track",
            duration_ms=180000,
            features_synced=True,
        )
        ListeningHistory.objects.create(
            user=self.user, track=self.track, played_at=timezone.now()
        )

    def test_t2_auth_401_and_staff_403_precede_503(self):
        """Xác nhận chưa đăng nhập vẫn 401, user thường gọi codebase/index vẫn 403 và staff nhận 503."""
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            self.assertEqual(self.client.get("/api/analytics/summary/").status_code, 401)
            self.assertEqual(self.client.post("/api/ai/persona/generate/").status_code, 401)
            self.assertEqual(self.client.post("/api/ai/codebase/index/").status_code, 401)

            self.client.force_authenticate(user=self.user)
            self.assertEqual(self.client.post("/api/ai/codebase/index/").status_code, 403)
            self.assertEqual(self.client.get("/api/analytics/summary/").status_code, 503)

            self.client.force_authenticate(user=self.staff)
            r_staff = self.client.post("/api/ai/codebase/index/")
            self.assertEqual(r_staff.status_code, 503)
            self.assertEqual(r_staff.json().get("code"), SPOTIFY_CONTAINMENT_CODE)

    def test_t3_prepopulated_cache_still_returns_503(self):
        """Xác nhận đối chứng cờ tắt trả đúng sentinel từ cache và cờ bật trả 503."""
        import hashlib
        from analytics.services.caching import build_analytics_cache_key
        from ai_engine.services.rag import service as rag_service_mod

        self.client.force_authenticate(user=self.user)

        # 1. Analytics summary cache
        sum_key = build_analytics_cache_key(self.user.id, "summary", "30d")
        cache.set(
            sum_key,
            {
                "total_plays": 99999,
                "total_duration_ms": 0,
                "total_hours": 0.0,
                "unique_artists_count": 0,
                "unique_albums_count": 0,
                "unique_tracks_count": 0,
                "time_range": "30d",
            },
            timeout=300,
        )

        # 2. Music facts cache
        facts_key = f"user_music_facts:{self.user.id}:week"
        cache.set(
            facts_key,
            {
                "facts": [
                    {
                        "id": "cache-sentinel",
                        "category": "milestone",
                        "badge": "Sentinel",
                        "title": "CACHE_FACTS_SENTINEL",
                        "description": "Bạn đang xem cache",
                        "metric_highlight": "777 lượt",
                        "evidence": "sentinel",
                    }
                ],
                "agent_meta": {"agent_name": "Sentinel", "provider_used": "cache", "tools_called": []},
                "period_key": "week",
                "period_label": "Tuần này",
            },
            timeout=300,
        )

        # 3. Codebase RAG cache (dùng singleton fake store để không chạm data thật)
        rag_query_text = "cache sentinel rag question"
        rag_key = f"codebase_rag_query:{hashlib.sha256((rag_query_text + 'full_cascade').encode()).hexdigest()}"
        cache.set(
            rag_key,
            {
                "query": rag_query_text,
                "answer": "CACHE_RAG_SENTINEL",
                "citations": [],
                "verification": {"is_escape_hatch": False, "all_valid": True},
                "latency_ms": 1.0,
                "retrieved_chunks_count": 1,
            },
            timeout=300,
        )
        orig_singleton = rag_service_mod._service_singleton
        self.addCleanup(setattr, rag_service_mod, "_service_singleton", orig_singleton)
        chroma_fake, bm25_fake = _make_fake_rag_service_stores()
        chroma_fake.count.return_value = 1
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False):
            rag_service_mod._service_singleton = rag_service_mod.CodebaseRAGService(
                chroma_store=chroma_fake, bm25_store=bm25_fake
            )

        # Đối chứng cờ tắt -> phải trả đúng sentinel trong cache
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False):
            r_sum_off = self.client.get("/api/analytics/summary/?time_range=30d")
            self.assertEqual(r_sum_off.status_code, 200)
            self.assertEqual(r_sum_off.json()["total_plays"], 99999)

            r_facts_off = self.client.get("/api/ai/facts/?period=week")
            self.assertEqual(r_facts_off.status_code, 200)
            self.assertEqual(r_facts_off.json()["facts"][0]["title"], "CACHE_FACTS_SENTINEL")

            r_rag_off = self.client.post(
                "/api/ai/codebase/query/",
                {"query": rag_query_text, "mode": "full_cascade", "use_cache": True},
                format="json",
            )
            self.assertEqual(r_rag_off.status_code, 200)
            self.assertEqual(r_rag_off.json()["answer"], "CACHE_RAG_SENTINEL")

        # Cờ bật -> tất cả phải trả 503, không lộ dữ liệu cache
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            r_sum_on = self.client.get("/api/analytics/summary/?time_range=30d")
            r_facts_on = self.client.get("/api/ai/facts/?period=week")
            r_rag_on = self.client.post(
                "/api/ai/codebase/query/",
                {"query": rag_query_text, "mode": "full_cascade", "use_cache": True},
                format="json",
            )
            for resp in (r_sum_on, r_facts_on, r_rag_on):
                self.assertEqual(resp.status_code, 503)
                self.assertEqual(resp.json().get("code"), SPOTIFY_CONTAINMENT_CODE)
                self.assertNotIn("SENTINEL", resp.content.decode("utf-8"))

    def test_t4_invalid_body_returns_503_and_no_persona_cooldown(self):
        """Xác nhận body sai định dạng vẫn nhận 503 thay vì 400 và không ghi khóa cooldown."""
        self.client.force_authenticate(user=self.user)
        cooldown_key = f"user_persona_cooldown:{self.user.id}"
        cache.delete(cooldown_key)

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True, AI_USER_COOLDOWN_SECONDS=60):
            r_persona = self.client.post(
                "/api/ai/persona/generate/", {"period_type": "INVALID_PERIOD"}, format="json"
            )
            r_rag = self.client.post("/api/ai/codebase/query/", {}, format="json")
            r_asst = self.client.post("/api/ai/assistant/query/", {"query": ""}, format="json")
            r_rec = self.client.get("/api/ai/recommendations/")

        for resp in (r_persona, r_rag, r_asst, r_rec):
            self.assertEqual(resp.status_code, 503)
            self.assertEqual(resp.json().get("code"), SPOTIFY_CONTAINMENT_CODE)
        self.assertIsNone(cache.get(cooldown_key))


class WP01bServiceAndLoopTests(TestCase):
    """Kiểm thử 19 hàm dịch vụ R3 (0 DB query) và vòng lặp ReAct bật cờ giữa chừng (T5, T8)."""

    def setUp(self):
        """Khởi tạo user và khoảng thời gian mẫu."""
        cache.clear()
        self.user = User.objects.create_user(username="wp01b_svc_user", password="pw")
        self.start_dt = timezone.now() - timedelta(days=7)
        self.end_dt = timezone.now()

    def test_t5_all_r3_services_raise_containment_with_zero_db_queries(self):
        """Gọi trực tiếp đủ 19 hàm dịch vụ ở R3 khi cờ bật: ném SpotifyContainmentError và 0 query."""
        from analytics.services import calculations, filters
        from ai_engine.services import ai_persona, knn_recommender
        from ai_engine.services.assistant.music_tools import collect_music_insights_bundle
        from ai_engine.services.assistant.service import HybridAssistantService
        from ai_engine.services.assistant.website_support import query_website_support
        from ai_engine.services.facts_agent import (
            generate_heuristic_facts,
            get_or_generate_music_facts,
            run_music_facts_agent,
        )

        assistant = HybridAssistantService()
        calls = [
            ("get_listening_summary", lambda: calculations.get_listening_summary(self.user, self.start_dt, self.end_dt)),
            ("get_top_tracks", lambda: calculations.get_top_tracks(self.user, self.start_dt, self.end_dt)),
            ("get_top_artists", lambda: calculations.get_top_artists(self.user, self.start_dt, self.end_dt)),
            ("get_top_albums", lambda: calculations.get_top_albums(self.user, self.start_dt, self.end_dt)),
            ("get_radar_features", lambda: calculations.get_radar_features(self.user, self.start_dt, self.end_dt)),
            ("get_listening_heatmap", lambda: calculations.get_listening_heatmap(self.user, self.start_dt, self.end_dt)),
            ("get_bar_chart_race", lambda: calculations.get_bar_chart_race(self.user, self.start_dt, self.end_dt)),
            ("get_weekly_comparison", lambda: calculations.get_weekly_comparison(self.user, self.start_dt, self.end_dt)),
            ("get_genre_distribution", lambda: calculations.get_genre_distribution(self.user, self.start_dt, self.end_dt)),
            ("get_calendar_periods", lambda: filters.get_calendar_periods(self.user)),
            ("get_song_recommendations", lambda: knn_recommender.get_song_recommendations("any_id")),
            ("extract_user_music_context", lambda: ai_persona.extract_user_music_context(self.user)),
            ("generate_and_save_persona", lambda: ai_persona.generate_and_save_persona(self.user)),
            ("get_or_generate_music_facts", lambda: get_or_generate_music_facts(self.user)),
            ("run_music_facts_agent", lambda: run_music_facts_agent(self.user, self.start_dt, self.end_dt)),
            ("generate_heuristic_facts", lambda: generate_heuristic_facts(self.user, self.start_dt, self.end_dt)),
            ("handle_query", lambda: assistant.handle_query(self.user, "tuần này tôi nghe gì")),
            ("collect_music_insights_bundle", lambda: collect_music_insights_bundle(self.user, "tuần này")),
            ("query_website_support", lambda: query_website_support("hướng dẫn")),
        ]
        self.assertEqual(len(calls), 19)

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            for label, fn in calls:
                with self.subTest(service=label):
                    with self.assertNumQueries(0):
                        with self.assertRaises(SpotifyContainmentError):
                            fn()

    def test_t8_react_loop_stops_next_llm_call_when_flag_enabled_mid_loop(self):
        """Bật cờ bên trong tool sau khi guard execute_agent_tool đã qua: vòng 2 bị chặn, không heuristic."""
        from ai_engine.services.facts_agent import agent as agent_mod
        from ai_engine.services.facts_agent import harness as harness_mod

        tool_call = SimpleNamespace(
            id="tc_1",
            function=SimpleNamespace(name="query_artist_dominance", arguments="{}"),
        )
        first_msg = SimpleNamespace(role="assistant", content="", tool_calls=[tool_call])
        first_completion = SimpleNamespace(choices=[SimpleNamespace(message=first_msg)])

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = first_completion

        def _tool_flips_flag(*args, **kwargs):
            """Bật cờ bên trong tool sau khi guard của execute_agent_tool đã đi qua."""
            settings.SPOTIFY_CONTAINMENT_ENABLED = True
            return {"has_data": False}

        with override_settings(**_fake_llm_env(SPOTIFY_CONTAINMENT_ENABLED=False, AI_PROVIDER="groq")), patch(
            "groq.Groq", return_value=fake_client
        ), patch.dict(
            harness_mod.ALLOWED_TOOLS, {"query_artist_dominance": _tool_flips_flag}
        ), patch(
            "ai_engine.services.facts_agent.agent.generate_heuristic_facts"
        ) as mock_heuristic:
            with self.assertRaises(SpotifyContainmentError):
                agent_mod.run_music_facts_agent(self.user, self.start_dt, self.end_dt)
            self.assertEqual(fake_client.chat.completions.create.call_count, 1)
            mock_heuristic.assert_not_called()

        # Ca riêng cho execute_agent_tool: ném SpotifyContainmentError, không biến thành {"error": ...}
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            with self.assertRaises(SpotifyContainmentError):
                harness_mod.execute_agent_tool(
                    "query_artist_dominance", {}, self.user, self.start_dt, self.end_dt
                )


class WP01bMemoryAndAllowedFlowsTests(TestCase):
    """Kiểm thử chặn ghi bộ nhớ trợ lý (T11), các luồng R7 (T12) và bất biến R8 (T13)."""

    def setUp(self):
        """Khởi tạo user, hồ sơ Spotify và một bản ghi lịch sử mẫu."""
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="spotify_sp_wp01b_r7", password="pw")
        self.profile = SpotifyProfile.objects.create(
            user=self.user,
            spotify_id="sp_wp01b_r7",
            display_name="R7 Listener",
            email="r7@example.com",
            country="VN",
            encrypted_access_token=encrypt_token("r7_acc"),
            encrypted_refresh_token=encrypt_token("r7_ref"),
            token_expires_at=timezone.now() + timedelta(hours=1),
            is_sync_active=True,
        )
        self.artist = Artist.objects.create(spotify_id="r7_art", name="R7 Artist")
        self.track = Track.objects.create(spotify_id="r7_trk", name="R7 Track", duration_ms=195000)
        self.track.artists.add(self.artist)
        ListeningHistory.objects.create(
            user=self.user, track=self.track, played_at=timezone.now()
        )

    def test_t11_memory_writes_blocked_and_clear_session_always_works(self):
        """Xác nhận 3 hàm ghi bộ nhớ ném SpotifyContainmentError, cache giữ nguyên và clear_session hoạt động."""
        from ai_engine.services.assistant.memory_tools import tool_update_session_memory
        from ai_engine.services.assistant.session_store import (
            append_domain_turn,
            clear_session,
            get_session_state,
            save_persistent_memory,
        )

        # Nạp sẵn một lượt hội thoại khi cờ tắt
        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=False):
            append_domain_turn(
                self.user.id, "mem_sid", "music_insights", "câu hỏi cũ", "trả lời cũ", "Tuần này"
            )
            save_persistent_memory(
                self.user.id, "mem_sid", "music_insights", {"active_artist": "Old Artist"}
            )
        before_state = get_session_state(self.user.id, "mem_sid")

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            with self.assertRaises(SpotifyContainmentError):
                append_domain_turn(
                    self.user.id, "mem_sid", "music_insights", "câu hỏi mới", "trả lời mới"
                )
            with self.assertRaises(SpotifyContainmentError):
                save_persistent_memory(
                    self.user.id, "mem_sid", "music_insights", {"active_artist": "New Artist"}
                )
            with self.assertRaises(SpotifyContainmentError):
                tool_update_session_memory(
                    self.user.id,
                    "mem_sid",
                    "music_insights",
                    [{"action": "set", "field": "active_artist", "value": "New Artist"}],
                )
            self.assertEqual(get_session_state(self.user.id, "mem_sid"), before_state)

            # clear_session trực tiếp
            clear_session(self.user.id, "mem_sid")
            self.assertEqual(get_session_state(self.user.id, "mem_sid")["music_total_turns"], 0)

            # Xóa qua POST và DELETE
            self.client.force_authenticate(user=self.user)
            r_post = self.client.post(
                "/api/ai/assistant/session/clear/", {"session_id": "mem_sid"}, format="json"
            )
            self.assertEqual(r_post.status_code, 200)
            r_del = self.client.delete("/api/ai/assistant/session/clear/?session_id=mem_sid")
            self.assertEqual(r_del.status_code, 200)

    def test_t12_all_r7_flows_work_when_contained(self):
        """Xác nhận toàn bộ luồng R7 vẫn hoạt động khi cờ bật, gồm history/status và admin login."""
        from urllib.parse import parse_qs, urlparse

        with override_settings(SPOTIFY_CONTAINMENT_ENABLED=True):
            login_resp = self.client.get("/api/users/spotify/login/")
            self.assertEqual(login_resp.status_code, 200)
            state = parse_qs(urlparse(login_resp.json()["auth_url"]).query)["state"][0]

            mock_token = MagicMock(status_code=200, headers={})
            mock_token.json.return_value = {
                "access_token": "r7_new_acc",
                "refresh_token": "r7_new_ref",
                "expires_in": 3600,
            }
            mock_me = MagicMock(status_code=200, headers={})
            mock_me.json.return_value = {"id": "sp_wp01b_r7", "display_name": "R7 Listener"}

            def _fake_http(method, url, *args, **kwargs):
                """Giả lập /api/token và /v1/me cho callback R7."""
                return mock_token if "api/token" in url else mock_me

            with patch("requests.sessions.Session.request", side_effect=_fake_http), patch(
                "threading.Thread"
            ) as mock_thread:
                cb_resp = self.client.get(
                    f"/api/users/spotify/callback/?code=ok&state={state}",
                    HTTP_ACCEPT="text/html",
                )
            self.assertEqual(cb_resp.status_code, 302)
            mock_thread.assert_not_called()
            ex_code = parse_qs(urlparse(cb_resp["Location"]).query)["exchange_code"][0]

            ex_resp = self.client.post(
                "/api/users/spotify/exchange/", {"exchange_code": ex_code}, format="json"
            )
            self.assertEqual(ex_resp.status_code, 200)
            self.client.credentials(HTTP_AUTHORIZATION=f"Token {ex_resp.json()['token']}")

            self.assertEqual(self.client.get("/api/users/me/").status_code, 200)

            hist_resp = self.client.get("/api/tracker/history/")
            self.assertEqual(hist_resp.status_code, 200)
            self.assertEqual(hist_resp.json()["count"], 1)
            self.assertEqual(hist_resp.json()["results"][0]["track"]["spotify_id"], "r7_trk")

            status_resp = self.client.get("/api/tracker/status/")
            self.assertEqual(status_resp.status_code, 200)
            self.assertEqual(status_resp.json()["total_scrobbles"], 1)

            self.assertEqual(
                self.client.post("/api/ai/assistant/session/clear/", {"session_id": "s"}, format="json").status_code,
                200,
            )
            self.assertEqual(self.client.delete("/api/ai/assistant/session/clear/?session_id=s").status_code, 200)
            self.assertEqual(self.client.post("/api/users/spotify/disconnect/").status_code, 200)
            self.assertEqual(self.client.post("/api/users/logout/").status_code, 200)
            self.assertEqual(self.client.get("/admin/login/").status_code, 200)


class WP01bInvariantsTests(TestCase):
    """Kiểm thử bất biến R8 chưa được phủ bởi tests_rag_isolation.py (T13)."""

    def test_t13_rag_default_no_cross_encoder_and_no_spotify_playback_control(self):
        """Xác nhận RAG mặc định không tạo CrossEncoderReranker và không có route/tool điều khiển playback."""
        from django.urls import get_resolver
        from ai_engine.services.rag.retrieval.cascade import RetrievalCascade
        from ai_engine.services.rag.retrieval.reranker import TermSemanticReranker
        from ai_engine.services.facts_agent.harness import ALLOWED_TOOLS
        from tracker.services import ingestion
        from users.services import spotify_auth

        # Lưu ý: việc không tải model ONNX embedding đã được phủ ở RAGIsolationRegressionTests.
        chroma_fake, bm25_fake = _make_fake_rag_service_stores()
        with patch(
            "ai_engine.services.rag.retrieval.reranker.CrossEncoderReranker.__init__",
            side_effect=AssertionError("Không được khởi tạo CrossEncoderReranker"),
        ):
            cascade = RetrievalCascade(chroma_fake, bm25_fake)
        self.assertIsInstance(cascade.reranker, TermSemanticReranker)

        forbidden_markers = ("player/play", "player/pause", "player/next", "player/previous", "player/volume", "player/seek")

        def _collect_routes(patterns, prefix=""):
            """Duyệt đệ quy toàn bộ URL pattern đã đăng ký trong Django."""
            found = []
            for item in patterns:
                full = prefix + str(item.pattern)
                if hasattr(item, "url_patterns"):
                    found.extend(_collect_routes(item.url_patterns, full))
                else:
                    found.append(full)
            return found

        all_routes = _collect_routes(get_resolver().url_patterns)
        for marker in forbidden_markers:
            self.assertFalse(any(marker in r for r in all_routes))
            self.assertFalse(any(marker in t for t in ALLOWED_TOOLS))
        for mod in (ingestion, spotify_auth):
            for name, val in vars(mod).items():
                if isinstance(val, str) and "api.spotify.com" in val:
                    for marker in forbidden_markers:
                        self.assertNotIn(marker, val, f"Hằng {name} chứa endpoint playback {marker}")
