# Security & Privacy Standards

- **Doc ID:** `STD-SEC`
- **Trạng thái:** `active`
- **Phạm vi công khai:** Tài liệu chuẩn bảo mật cho public repository; **không** ghi thông tin bí mật, token mẫu thật hoặc hướng dẫn khai thác chi tiết đối với các điểm chưa xử lý ở `M3`.

---

## 1. Zero-Leakage & Quản Lý Bí Mật

1. **Tuyệt đối không hardcode secrets:** Không đưa `SECRET_KEY`, `FERNET_SECRET_KEY`, `SPOTIFY_CLIENT_SECRET`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `LLM_API_KEY`, hoặc `DATABASE_URL` chứa mật khẩu vào bất kỳ tệp nguồn, test hoặc tài liệu tracked nào (`.py`, `.ts`, `.tsx`, `.md`, `.json`, `.yml`, `.toml`).
2. **Bảo vệ `.gitignore`:** Các tệp `.env`, `*.env`, `db.sqlite3*`, `*.pem`, `*.key`, `*.log`, `artifacts/`, `backend/ai_engine/data/`, `owner_md/`, `.vscode/` phải luôn bị `.gitignore` chặn.
3. **Vệ sinh payload & log:**
   - API serializers trả về client (như `SpotifyProfileSerializer`) bắt buộc loại trừ `encrypted_access_token` và `encrypted_refresh_token`.
   - Che giấu header `Authorization: Bearer ...` và token trong log ứng dụng và log kiểm định (`redact_secrets` -> `***REDACTED***`).
   - Toàn bộ token Spotify lưu DB phải mã hóa xác thực bằng Fernet (AES-128-CBC + HMAC-SHA256, khóa 32 bytes qua `FERNET_SECRET_KEY`) và chỉ giải mã trong bộ nhớ ngay trước khi gọi Spotify API.

---

## 2. Phân Quyền, Truy Vấn & Bảo Vệ Dữ Liệu Người Dùng

1. **Least Privilege & Chống truy cập chéo người dùng:**
   - DRF mặc định `DEFAULT_PERMISSION_CLASSES = ['rest_framework.permissions.IsAuthenticated']`. Mọi endpoint xử lý dữ liệu cá nhân phải kiểm tra sở hữu theo `request.user`.
   - Danh sách endpoint công khai chủ đích giới hạn ở luồng khởi tạo OAuth (`login/`, `callback/`, `exchange/`); chính sách cụ thể của `logout/` (`D04`) và `api/ai/codebase/query/` (`D02`) nằm trong lộ trình xử lý tại `M3`.
2. **Phòng thủ Injection & XSS:**
   - 100% truy vấn DB qua Django ORM với tham số hóa; cấm raw SQL nối chuỗi.
   - Frontend React không dùng `dangerouslySetInnerHTML` với dữ liệu động/Markdown chưa sanitize; không render raw HTML từ phản hồi LLM.
3. **Giảm thiểu dữ liệu gửi LLM & Phòng thủ RAG (`Prompt Injection`):**
   - Chỉ truyền thống kê cần thiết trong ngữ cảnh cho phép theo người dùng hiện tại; chặn và ghi nhận kiểm định đối với hành vi rò rỉ cấu hình/prompt nội bộ (`security_guard.py`).
   - **Ranh giới RAG Ingestion Allowlist (`implemented` vs `target M3`):** Ở phạm vi ingestion đã triển khai, cả `IngestionPipeline.run()` và `chunk_single_file()` đều áp dụng strict allowlist chỉ cho phép `backend/**/*.py` và tài liệu gốc `README.md`; loại trừ `CONTRIBUTING.md`, `SECURITY.md`, `docs/`, `.agents/`, `owner_md/`, `.env`, DB và file dữ liệu. Tài liệu trong corpus RAG không có quyền ghi đè chính sách bảo mật. Về phân quyền truy cập endpoint RAG (`target M3`), chính sách chi tiết cho `api/ai/codebase/query/` (`D02`) sẽ được chốt và kiểm thử runtime tại `M3-S1.2`.

---

## 3. Ranh Giới Hiện Tại (`as-built`) & Lộ Trình `M3`

- Kiểm toán tĩnh tại `scripts/verification/security_check.py` quét bí mật trên mã nguồn và tài liệu tracked (`docs/`, `.agents/`), kiểm tra `.gitignore`, serializer, Fernet roundtrip và liệt kê quyền tĩnh trên 28 routes; kết quả pass tĩnh **không thay thế** runtime authorization & concurrency tests ở `M3` (`S1`).
- Các hạng mục ổn định bảo mật ở cấp sản phẩm (atomic OAuth state/exchange consume, rà soát phân quyền endpoint `D01`/`D02`/`D04`, rate limiting/expense bounds `D10`, production config fail-fast, indirect injection boundary) đã được lập lịch đầy đủ trong `M3A` (`M3-ENV`, `M3-S1.1`–`M3-S1.6`).
- Nếu phát hiện bí mật từng lỡ lọt vào lịch sử Git hoặc lỗi bảo mật nghiêm trọng ở nhánh công khai: dừng mở rộng exposure, báo ngay Project Owner để thu hồi/xoay vòng khóa (`rotation`) và xử lý theo quy trình `security-incident-and-fix`.
