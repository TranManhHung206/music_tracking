"""Cấu hình Django cô lập tuyệt đối cho kiểm thử deterministic offline (M1-NET)."""

import os
from unittest.mock import patch
from cryptography.fernet import Fernet

# Thiết lập biến môi trường giả trước khi nạp settings.py để chặn đọc bí mật thật từ .env
os.environ["SECRET_KEY"] = "test-only-isolated-django-secret-key-0000"
os.environ["DEBUG"] = "False"
os.environ["FERNET_SECRET_KEY"] = Fernet.generate_key().decode("ascii")
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["USE_REDIS_CACHE"] = "False"
os.environ["SPOTIFY_CLIENT_ID"] = "dummy-spotify-client-id"
os.environ["SPOTIFY_CLIENT_SECRET"] = "dummy-spotify-client-secret"
os.environ["SPOTIFY_REDIRECT_URI"] = "http://127.0.0.1:8000/api/users/spotify/callback/"
os.environ["AI_PROVIDER"] = "groq"
os.environ["GROQ_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_MODEL"] = ""
os.environ["LLM_MODEL_BACKUP"] = ""
os.environ["AI_MODEL_CUSTOM"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENAI_BASE_URL"] = ""
# Đặt cờ chặn tắt tường minh trong suite kiểm thử cũ; test mới dùng override_settings để bật.
os.environ["SPOTIFY_CONTAINMENT_ENABLED"] = "false"

# Chặn đọc .env ngay tại biên thư viện, không phụ thuộc biến môi trường thủ công.
with patch("dotenv.load_dotenv", return_value=False), patch("dotenv.main.DotEnv.dict", return_value={}):
    from config.settings import *  # noqa: E402, F403
    # Nạp trước Chroma khi dotenv bị chặn; SDK tạo settings ngay trong module imports.
    import chromadb as _test_chromadb  # noqa: E402, F401

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "musictrack-isolated-test-cache",
        "TIMEOUT": 1800,
    }
}

TEST_RUNNER = "config.test_runner.IsolatedDiscoverRunner"
SPOTIFY_CONTAINMENT_ENABLED = False
