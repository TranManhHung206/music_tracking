---
name: system-security-audit
description: Kiểm tra và kiểm toán tính bảo mật hệ thống, phát hiện lỗ hổng bảo mật, ngăn chặn rò rỉ secrets, kiểm soát phân quyền endpoint và chống tấn công trục lợi.
---

# SYSTEM SECURITY AUDIT SKILL

> **Trạng thái:** `active (partial — runtime auth chờ M3)` — Kiểm toán tĩnh đã hợp nhất vào `scripts/verification/security_check.py`; wrapper `verify_system_security.py` ủy quyền cho module chuẩn.
> **Lưu ý (`C-03`, `C-12`, `M3`):** Scanner tĩnh kiểm tra 28 routes động, `FERNET_SECRET_KEY`, sanitizer và tệp governance được track. Kết quả pass của script tĩnh **chỉ là kiểm tra bổ trợ, không thay thế kiểm thử phân quyền runtime ở `M3` (`S1`)**.

Tài liệu hướng dẫn quy trình kiểm toán bảo mật định kỳ hoặc trước mỗi đợt phát hành cho dự án Music Analytics Dashboard.

---

## 1. Mục Tiêu & Phạm Vi Kiểm Toán

Hệ thống Music Analytics Dashboard xử lý thông tin đăng nhập người dùng, token Spotify (Access Token, Refresh Token), lịch sử nghe nhạc cá nhân và các truy vấn LLM/RAG. Hệ thống phải được bảo vệ trước các mối đe dọa:
1. Rò rỉ bí mật (Secrets Leakage): API keys, client secrets, khóa Fernet và database credentials không được xuất hiện trong source code hoặc logs.
2. Lộ token người dùng qua API (Token Exposure): Serializers tuyệt đối không trả về trường token hoặc encrypted token cho client.
3. Lỗ hổng phân quyền (Broken Access Control): Mọi endpoint dữ liệu cá nhân, AI hoặc quản trị phải kiểm soát xác thực/phân quyền ở server.
4. Tấn công SQL Injection: Sử dụng Django ORM có tham số hóa, không nối chuỗi SQL thô.
5. Tấn công XSS, CSRF & CORS sai cấu hình: Kiểm soát sanitize Markdown/URL, không dùng `dangerouslySetInnerHTML`, giới hạn CORS origins.
6. Lạm dụng tần suất & AI Prompt Injection: Áp dụng throttling, backoff HTTP 429, giới hạn đầu vào và phòng thủ rò rỉ qua RAG/Assistant (`security_guard.py`).

---

## 2. Quy Trình Thực Hiện Kiểm Toán Tự Động

Chạy cổng kiểm định chuẩn hoặc kiểm toán bảo mật tĩnh hiện hành:
```powershell
.\.venv\Scripts\python.exe scripts/verify.py --profile deterministic
# Hoặc chạy riêng script kiểm toán tĩnh bổ trợ:
.\.venv\Scripts\python.exe scripts/verification/security_check.py --json
```

Và chạy kết hợp với test suite Django cô lập (`.\.venv\Scripts\python.exe backend/manage.py test users ai_engine config.tests_fe_be_contract --settings=config.settings_test`) trong quá trình kiểm chứng cục bộ; kiểm thử phân quyền runtime đầy đủ tiếp tục thực hiện ở `M3`.

---

## 3. Các Tiêu Chí Kiểm Tra (Security Test Cases)

1. **Zero Hardcoded Secrets:** Quét mã nguồn không chứa key/secret thật; `.gitignore` chặn `.env`, `*.env`, `db.sqlite3`.
2. **Token Sanitization:** `SpotifyProfileSerializer` loại trừ `encrypted_access_token` và `encrypted_refresh_token`.
3. **Endpoint Authorization:** `REST_FRAMEWORK` mặc định `IsAuthenticated`; các route `AllowAny` hiện gồm luồng OAuth công khai (`spotify/login/`, `spotify/callback/`, `spotify/exchange/`) và `logout/` *(tạm thời `AllowAny`, đang chờ quyết định chính sách `D04` ở `M3-S1.4`)*. `CodebaseIndexView` yêu cầu `IsAdminUser`, và kiểm soát truy cập `CodebaseQueryView` / `SongRecommendationsView` thuộc lộ trình `M3`.
4. **DB Query Safety (SQL Injection):** Backend dùng Django ORM, không dùng `.raw()` / `.execute()` nối chuỗi hay f-string.
5. **Encryption Integrity:** Mã hóa xác thực Fernet (AES-128-CBC + HMAC-SHA256) hoạt động ổn định với khóa `FERNET_SECRET_KEY` đọc từ biến môi trường.
