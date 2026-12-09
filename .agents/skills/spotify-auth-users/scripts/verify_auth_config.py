"""
Verification Script for spotify-auth-users Skill
Validates Fernet (AES-128-CBC + HMAC-SHA256) encryption roundtrip, scope configuration,
token/profile schemas, token authentication setup, and graceful OAuth error redirect.
Tuan thu quy tac: Khong su dung emoji hoac icon ky tu.
"""
import sys
import json
import os
from unittest.mock import patch

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
BACKEND_DIR = os.path.join(WORKSPACE_DIR, "backend")

REQUIRED_SCOPES = {
    "user-read-recently-played",
    "user-top-read",
    "user-read-private",
    "user-read-email"
}

def test_scope_completeness():
    """Kiểm tra các Spotify OAuth scopes bắt buộc trong tài liệu tham chiếu."""
    print("[1/7] Checking Required Scopes Definition...")
    spec_path = os.path.join(os.path.dirname(__file__), "..", "references", "oauth_flow_and_scopes.md")
    with open(spec_path, "r", encoding="utf-8") as f:
        content = f.read()
    for scope in REQUIRED_SCOPES:
        assert scope in content, f"Scope missing from specification: {scope}"
    print("      [OK] All required scopes are properly documented.")

def test_token_response_schema():
    """Kiểm tra cấu trúc payload phản hồi token OAuth mẫu."""
    print("[2/7] Validating Token Response Schema...")
    sample_path = os.path.join(os.path.dirname(__file__), "..", "examples", "spotify_token_response.json")
    with open(sample_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    required_keys = ["access_token", "token_type", "scope", "expires_in", "refresh_token"]
    for k in required_keys:
        assert k in data, f"Missing key in token response: {k}"
    assert data["token_type"].lower() == "bearer"
    assert isinstance(data["expires_in"], int)
    print("      [OK] Token response schema matches OAuth 2.0 standards.")

def test_user_profile_schema_sanitization():
    """Kiểm tra payload profile mẫu không chứa trường token nhạy cảm."""
    print("[3/7] Validating User Profile Payload Schema & Zero-Leakage...")
    profile_path = os.path.join(os.path.dirname(__file__), "..", "examples", "user_profile_payload.json")
    with open(profile_path, "r", encoding="utf-8") as f:
        profile = json.load(f)
    required_fields = ["id", "spotify_id", "display_name", "is_sync_active"]
    for field in required_fields:
        assert field in profile, f"Missing field in profile payload: {field}"
    assert "encrypted_access_token" not in profile, "Security breach: raw/encrypted token exposed in public profile payload!"
    assert "encrypted_refresh_token" not in profile, "Security breach: raw/encrypted token exposed in public profile payload!"
    print("      [OK] User profile schema sanitized and safe from token leaks.")

def test_real_fernet_encryption_service():
    """Kiểm tra mã hóa và giải mã Fernet (AES-128-CBC + HMAC-SHA256) không đọc tệp .env thật."""
    print("[4/7] Validating Fernet (AES-128-CBC + HMAC-SHA256) Encryption Service (No-.env Isolated Test)...")
    sys.path.insert(0, BACKEND_DIR)
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_test"
    import django

    # Chặn dotenv.load_dotenv trước khi nạp settings để bảo đảm không đọc tệp .env trên đĩa
    with patch("dotenv.load_dotenv", return_value=False):
        django.setup()

    from django.conf import settings
    from users.services.encryption import encrypt_token, decrypt_token
    assert settings.DATABASES["default"]["NAME"] == ":memory:", (
        "Isolated test check must use :memory: database, never local .env database."
    )
    raw_token = "BQC6SAMPLE_SECRET_ACCESS_TOKEN_REAL_FERNET_XYZ123"

    cipher_text = encrypt_token(raw_token)
    assert cipher_text != raw_token, "Encryption failed: cipher matches plaintext"
    assert isinstance(cipher_text, str) and len(cipher_text) > 20, "Ciphertext invalid"

    decrypted_token = decrypt_token(cipher_text)
    assert decrypted_token == raw_token, f"Decryption failed: expected {raw_token}, got {decrypted_token}"
    print("      [OK] Isolated Fernet (AES-128-CBC + HMAC-SHA256) encryption/decryption roundtrip verified.")

def test_token_auth_and_cors_config():
    """Kiểm tra cấu hình DRF TokenAuthentication và CORS trong settings.py."""
    print("[5/7] Validating DRF Token Authentication & CORS Settings (Anti-Cookie-Mismatch)...")
    settings_file = os.path.join(BACKEND_DIR, "config", "settings.py")
    with open(settings_file, "r", encoding="utf-8") as f:
        settings_code = f.read()

    assert "rest_framework.authtoken" in settings_code, "settings.py missing 'rest_framework.authtoken' in INSTALLED_APPS"
    assert "TokenAuthentication" in settings_code, "settings.py missing TokenAuthentication in REST_FRAMEWORK defaults"
    print("      [OK] DRF Token Authentication configured properly for SPA architecture.")

def test_oauth_graceful_error_redirect():
    """Kiểm tra xử lý chuyển hướng lỗi OAuth an toàn trong SpotifyCallbackView."""
    print("[6/7] Validating OAuth Callback Graceful Error Redirection (Anti-500-HTML-Crash)...")
    views_file = os.path.join(BACKEND_DIR, "users", "views.py")
    with open(views_file, "r", encoding="utf-8") as f:
        views_code = f.read()

    # Kiem tra co logic redirect ve frontend khi loi thay vi crash trang 500
    assert "auth_error=" in views_code, "SpotifyCallbackView must redirect with auth_error query param on exception"
    assert "redirect(" in views_code, "SpotifyCallbackView must use redirect() on callback errors"
    print("      [OK] OAuth callback implements graceful frontend redirect on connection errors.")

def test_user_timezone_middleware_and_model():
    """Kiểm tra cấu hình middleware múi giờ người dùng và header X-Timezone."""
    print("[7/7] Validating User Timezone Middleware & Dynamic Timezone Configuration...")
    settings_file = os.path.join(BACKEND_DIR, "config", "settings.py")
    with open(settings_file, "r", encoding="utf-8") as f:
        settings_code = f.read()

    assert "users.middleware.UserTimezoneMiddleware" in settings_code, "settings.py missing UserTimezoneMiddleware in MIDDLEWARE"
    assert "x-timezone" in settings_code, "settings.py missing 'x-timezone' in CORS_ALLOW_HEADERS"

    middleware_file = os.path.join(BACKEND_DIR, "users", "middleware.py")
    assert os.path.exists(middleware_file), "Missing users/middleware.py"
    with open(middleware_file, "r", encoding="utf-8") as f:
        mw_code = f.read()

    assert "timezone.activate" in mw_code and "timezone.deactivate" in mw_code, "middleware must activate and deactivate timezone cleanly"
    print("      [OK] UserTimezoneMiddleware and CORS x-timezone header properly configured.")

def main():
    """Thực thi bộ kiểm tra tĩnh bổ trợ cho skill spotify-auth-users."""
    try:
        print("=== Running spotify-auth-users Enhanced Verification Suite ===")
        test_scope_completeness()
        test_token_response_schema()
        test_user_profile_schema_sanitization()
        test_real_fernet_encryption_service()
        test_token_auth_and_cors_config()
        test_oauth_graceful_error_redirect()
        test_user_timezone_middleware_and_model()
        print("\n[VERIFICATION] ALL CHECKS PASSED")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n[VERIFICATION FAILED]: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[UNEXPECTED ERROR]: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
