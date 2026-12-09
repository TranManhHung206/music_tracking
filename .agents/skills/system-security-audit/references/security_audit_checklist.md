# BẢNG KIỂM TRA BẢO MẬT HỆ THỐNG (SECURITY AUDIT CHECKLIST)

> **Trạng thái:** `active (partial — runtime auth chờ M3)` — Đã chuẩn hóa tên biến theo `backend/config/settings.py` và tích hợp kiểm toán tĩnh tại `scripts/verification/security_check.py`; kiểm thử phân quyền runtime thực hiện ở `M3`.

Tài liệu quy định chi tiết các tiêu chuẩn bảo mật bắt buộc cần tuân thủ trong dự án Music Analytics Dashboard.

---

## 1. Quản Lý Bí Mật & Biến Môi Trường (Secrets Management)

* Quy định 1.1: Tuyệt đối không lưu trữ API key, client secret hoặc private key trực tiếp trong repository.
* Quy định 1.2: Toàn bộ các biến nhạy cảm phải nằm trong `backend/.env` và được đọc thông qua `os.getenv()`:
  - `SECRET_KEY` (khớp `settings.py`, không dùng `DJANGO_SECRET_KEY`)
  - `FERNET_SECRET_KEY` (khớp `settings.py`, không dùng `FERNET_ENCRYPTION_KEY` hay `TOKEN_ENCRYPTION_KEY`)
  - `SPOTIFY_CLIENT_ID`
  - `SPOTIFY_CLIENT_SECRET`
  - `SPOTIFY_REDIRECT_URI`
  - Cấu hình AI tùy `AI_PROVIDER`: `LLM_API_KEY` / `GROQ_API_KEY` / `GEMINI_API_KEY` (lưu ý `G-D07`: test deterministic chạy offline không yêu cầu key thật)
* Quy định 1.3: File `.gitignore` ở thư mục gốc phải chặn `.env`, `*.env`, `db.sqlite3`, `*.pem`, `*.key` (đã áp dụng và kiểm chứng tự động qua `scripts/verification/security_check.py`).

---

## 2. Bảo Vệ Token & Dữ Liệu Người Dùng (Data Privacy & Encryption)

* Quy định 2.1: Trước khi lưu access token và refresh token vào cơ sở dữ liệu, bắt buộc mã hóa xác thực bằng Fernet (AES-128-CBC + HMAC-SHA256, qua `backend/users/services/encryption.py`) với `FERNET_SECRET_KEY`.
* Quy định 2.2: Tuyệt đối không lưu trữ Plaintext Token trong database.
* Quy định 2.3: API Serializer trả về cho Frontend phải loại bỏ hoàn toàn các trường chứa token hoặc encrypted token.
* Quy định 2.4: Log messages không được in Bearer token, password, `exchange_code`, client secret hoặc nội dung `.env` ra console hay log files.

---

## 3. Kiểm Soát Phân Quyền & Xác Thực (Authentication & Authorization)

* Quy định 3.1: Mọi API truy vấn dữ liệu cá nhân, AI hoặc kích hoạt sync bắt buộc kiểm tra xác thực `IsAuthenticated` và cô lập dữ liệu theo `request.user`.
* Quy định 3.2: Chỉ cho phép các endpoint công khai cho luồng OAuth tối thiểu (`spotify/login/`, `spotify/callback/`, `spotify/exchange/`); riêng `logout/` hiện tạm cấu hình `AllowAny` và đang chờ quyết định chính sách `D04` tại `M3-S1.4`; endpoint quản trị chỉ mục RAG (`codebase/index/`) yêu cầu `IsAdminUser`.
* Quy định 3.3: Mọi truy vấn dữ liệu cá nhân phải lọc theo `request.user`, không tin `user_id` do client gửi lên (xem thêm `M3-S1.1` và `M3-S1.2` cho chính sách KNN và Direct RAG).

---

## 4. An Toàn Truy Vấn Cơ Sở Dữ Liệu (SQL Injection Defense)

* Quy định 4.1: Chỉ sử dụng Django ORM built-in querysets (`filter`, `annotate`, `aggregate`, `select_related`, `prefetch_related`).
* Quy định 4.2: Nếu bắt buộc dùng raw SQL, phải dùng tham số hóa (`%s` hoặc `params`), cấm tuyệt đối nối chuỗi hoặc f-strings.

---

## 5. An Toàn Giao Tiếp Mạng, CORS & AI Guardrails

* Quy định 5.1: Chỉ cho phép CORS origin từ danh sách frontend tin cậy qua `CORS_ALLOWED_ORIGINS`.
* Quy định 5.2: Không bật `CORS_ALLOW_ALL_ORIGINS = True` hoặc `DEBUG = True` ở môi trường production (`M3-S1.5`).
* Quy định 5.3: Duy trì phòng vệ prompt injection, RAG allowlist (chỉ quét `backend/**/*.py` và `README.md`, loại trừ `CONTRIBUTING.md`, `SECURITY.md`, `docs/`, `.agents/` và `owner_md/`) và output sanitization qua `security_guard.py`.
