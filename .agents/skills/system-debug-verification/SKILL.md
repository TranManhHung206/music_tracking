---
name: system-debug-verification
description: "Quy trình kiểm tra toàn diện (Debug & Quality Gate) cho hệ thống Music Tracking sau mỗi giai đoạn: kiểm tra Backend Django, môi trường ảo Python, Frontend TypeScript/ESLint/Vite build, và chạy tự động các Verification Gates."
---

# System Debug & Verification Skill

> **Trạng thái:** `active` — Đã hợp nhất qua `scripts/verify.py` (`M1-VERIFY`); wrapper `run_system_debug.py` ủy quyền trực tiếp cho canonical CLI.
> **Lưu ý (`G-D03`, `G-D07`):**
> - Các kiểm thử deterministic chạy **offline/mocked mặc định** với `config.settings_test`, không yêu cầu API key LLM trả phí thật.
> - Test settings tự chặn dotenv; runner dùng `backend/config/rag_test_isolation.py` để inject RAG stores trước constructor, cô lập singletons theo suite/test và dọn clients/store tạm. Kiểm soát Python này không thay filesystem sandbox hoặc runtime authorization evidence. Không dùng DB/RAG thật của Owner làm fixture.
> - Correction IR-F01–04: nested violations chuyển lên parent; mọi client được thử đóng, lỗi gốc/cleanup được giữ và state được restore. Join/audit tracked threads trước suite RAG teardown, kiểm lỗi trễ sau teardown; timeout là failure, không containment của arbitrary survivors. Test settings nạp Chroma dưới dotenv guard, test client settings dùng `_env_file=None`. Chỉ có evidence serial; không suy parallel hoặc native integration từ synthetic probes.
> - Tên tệp phụ thuộc Python là `requirements.txt` (và `requirements-dev.txt`).

Kỹ năng này chuẩn hóa quy trình chẩn đoán lỗi và kiểm định chất lượng cho toàn bộ hệ thống Music Analytics Dashboard.

---

## 1. Mục Tiêu & Nguyên Tắc Vận Hành

Mục tiêu cốt lõi của kỹ năng là thiết lập quy trình chẩn đoán có hệ thống theo từng lớp (Layered Diagnostics), phát hiện sớm lỗi cú pháp, xung đột kiểu dữ liệu, thiếu sót thư viện và hồi quy chức năng.

### Nguyên Tắc Kiểm Tra:
1. Độc lập theo tầng: Kiểm tra từ tầng thấp (Môi trường, Khóa bí mật, Thư viện) lên tầng giữa (Django ORM, TypeScript Types) và tầng cao (Build bundle, Runtime tests, Verification Gates).
2. Tự động hóa có bằng chứng: Không dựa vào chuỗi chữ `"PASSED"` làm bằng chứng hoàn thành duy nhất; phải kiểm tra exit code = 0 và kết quả thực tế của từng bộ test (`C-12`).
3. Không bỏ qua lỗi: Xử lý triệt để cảnh báo TypeScript unused imports, ESLint warnings và unapplied migrations.

---

## 2. Quy Trình Debug Chuẩn Hóa 6 Bước

### Bước 1: Kiểm Tra Biến Môi Trường & Bí Mật (Environment & Secrets Audit)
- Kiểm tra sự tồn tại của file `backend/.env` cục bộ (hoặc đối chiếu mẫu [backend/.env.example](../../../backend/.env.example)).
- Xác nhận các khóa cốt lõi trong môi trường local/dev: `SECRET_KEY`, `FERNET_SECRET_KEY`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `DATABASE_URL` và cấu hình theo `AI_PROVIDER` thực tế (`openai_compatible` với `LLM_BASE_URL`/`LLM_API_KEY`/`LLM_MODEL`, hoặc `groq` với `GROQ_API_KEY`, hoặc `gemini` với `GEMINI_API_KEY`). Không đọc hay in giá trị bí mật ra báo cáo.
- Xác nhận `backend/.env` nằm trong [.gitignore](../../../.gitignore).

### Bước 2: Kiểm Tra Thư Viện Môi Trường Ảo Python (.venv Inspection)
- Đảm bảo các gói cốt lõi trong [requirements.txt](../../../requirements.txt) đã cài đặt đầy đủ trong `.venv`.
- Kiểm tra bằng lệnh:
  ```powershell
  .\.venv\Scripts\python.exe -c "import django, rest_framework, spotipy, celery, redis, cryptography, groq, sklearn; print('All Python core packages loaded.')"
  ```

### Bước 3: Kiểm Tra Tính Toàn Vẹn Backend Django (Cô Lập Với `config.settings_test`)
- Ưu tiên chạy cổng kiểm định chuẩn từ thư mục gốc (mặc định cô lập ngoại tuyến `G-D07`):
  ```powershell
  .\.venv\Scripts\python.exe scripts/verify.py --profile deterministic
  ```
- Khi cần chạy lệnh Django đơn lẻ, luôn chỉ định `--settings=config.settings_test` để không chạm `.env` và DB cục bộ:
  ```powershell
  cd backend
  ..\.venv\Scripts\python.exe manage.py check --settings=config.settings_test
  ..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings_test
  ..\.venv\Scripts\python.exe manage.py test users tracker analytics ai_engine config --settings=config.settings_test
  ```

### Bước 4: Kiểm Tra Kiểu Dữ Liệu, Linting & Runtime Tests Frontend
- Chạy ESLint, Node tests và TypeScript/Vite build:
  ```powershell
  cd frontend
  npm run lint
  npm test
  npm run build
  ```

### Bước 5: Kích Hoạt Kiểm Tra Tĩnh Bổ Trợ Của Từng Module (Không Bắt Buộc)
- Lưu ý: các script dưới đây thuộc các skill `stale` (trừ `verify_system_security.py`), **chỉ mang tính bổ trợ**, **không** phải mandatory product acceptance gates và không thay thế `scripts/verify.py` hoặc runtime tests với `--settings=config.settings_test`:
  - `python .agents/skills/spotify-auth-users/scripts/verify_auth_config.py`
  - `python .agents/skills/spotify-tracker-pipeline/scripts/verify_tracker_pipeline.py`
  - `python .agents/skills/music-analytics-engine/scripts/verify_analytics_engine.py`
  - `python .agents/skills/music-ai-insights/scripts/verify_ai_insights.py`
  - `python .agents/skills/frontend-analytics-ui/scripts/verify_frontend_ui.py`
  - `python .agents/skills/system-security-audit/scripts/verify_system_security.py`

### Bước 6: Chạy Cổng Kiểm Định Hợp Nhất (`scripts/verify.py`)
```powershell
.\.venv\Scripts\python.exe scripts/verify.py --profile deterministic
# Hoặc qua wrapper tương thích (ủy quyền trực tiếp cho canonical CLI):
.\.venv\Scripts\python.exe .agents/skills/system-debug-verification/scripts/run_system_debug.py
```
*Tiêu chuẩn nghiệm thu:* Mọi mandatory checks trong `scripts/verify.py` đều trả exit code = 0 và không dựa vào chuỗi chữ đơn lẻ (`C-12`).

---

## 3. Sổ Tay Tra Cứu Lỗi & Cách Khắc Phục Nhanh

Xem tài liệu chi tiết tại [references/debug_checklist_and_common_errors.md](references/debug_checklist_and_common_errors.md) để tra cứu mã lỗi và giải pháp xử lý tức thì khi gặp sự cố.
