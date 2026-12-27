# Local Development & Verification Runbook

- **Doc ID:** `RUN-DEV`
- **Trạng thái:** `active`

---

## 1. Thiết Lập Môi Trường Cục Bộ

1. **Tạo và kích hoạt Python virtual environment (`.venv`) tại thư mục gốc:**
   - Windows (PowerShell):
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     pip install -r requirements.txt -r requirements-dev.txt
     ```
   - Linux / macOS:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     pip install -r requirements.txt -r requirements-dev.txt
     ```
   - *(Lưu ý: `requirements.txt` đã nhúng sẵn `-c requirements-security-constraints.txt`, nên lệnh cài đặt chuẩn trên tự động áp dụng toàn bộ ràng buộc bảo mật bắc cầu.)*
2. **Cấu hình biến môi trường Backend:**
   - Sao chép [../../backend/.env.example](../../backend/.env.example) thành `backend/.env` và điền giá trị phát triển cục bộ của bạn (không bao giờ commit `backend/.env`).
   - Đảm bảo `SPOTIFY_REDIRECT_URI` (mặc định `http://127.0.0.1:8000/api/users/spotify/callback/`) khớp chính xác từng ký tự với Spotify Developer Dashboard.
   - Biến `SPOTIFY_CONTAINMENT_ENABLED` mặc định **bật** (thiếu, rỗng hoặc gõ sai đều coi là bật) để tạm khóa đồng bộ Spotify, làm giàu Deezer/iTunes, ước lượng heuristic, ghi CSV, toàn bộ 10 endpoint phân tích, KNN, 8 endpoint AI/RAG, mọi lời gọi LLM ra ngoài và ghi mới bộ nhớ trợ lý (trả HTTP 503 `code: "SPOTIFY_CONTAINMENT"` sau bước xác thực 401 / phân quyền 403). Đăng nhập, đăng xuất, ngắt kết nối, `assistant/session/clear/`, `tracker/history/`, `tracker/status/` và Django Admin vẫn hoạt động. Chỉ `false` hoặc `0` mới tắt tường minh. Trong `config.settings_test`, cờ được đặt tắt tường minh để giữ nguyên ý nghĩa các test cũ.
3. **Khởi tạo cơ sở dữ liệu & Frontend:**
   ```powershell
   .\.venv\Scripts\python.exe backend\manage.py migrate
   cd frontend
   npm ci
   ```

---

## 2. Chạy Kiểm Định Ngoại Tuyến Chuẩn (`scripts/verify.py`)

Không cần khóa API LLM thật hoặc mạng ngoài để chạy cổng kiểm định chuẩn:

```powershell
# Kiểm tra nhanh (static, typecheck, lint, security, format transition, tooling tests)
.\.venv\Scripts\python.exe scripts\verify.py --profile fast

# Kiểm tra đầy đủ (giống GitHub Actions CI, tạo coverage & diagnostic logs trong artifacts/)
.\.venv\Scripts\python.exe scripts\verify.py --profile deterministic --output artifacts\verify\local-deterministic.json
```

### Chạy riêng từng phần khi debug
- **Backend deterministic suite:**
  `.\.venv\Scripts\python.exe backend\manage.py test users tracker analytics ai_engine config --settings=config.settings_test`
- **Frontend checks:**
  `cd frontend && npm run lint && npm test && npm run test:coverage && npm run build`
- **Security & Format:**
  `.\.venv\Scripts\python.exe scripts\verification\security_check.py`
  `.\.venv\Scripts\python.exe scripts\verification\format_check.py --mode transition`

---

## 3. Khởi Chạy Ứng Dụng Phát Triển (`local/dev only`)

```powershell
# Terminal 1 — Backend
.\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

*(Tùy chọn khi bật Redis + Celery Beat theo `USE_REDIS_CACHE=True`: chạy Celery worker và Celery Beat từ `backend/` với `config` app. Lưu ý khi `SPOTIFY_CONTAINMENT_ENABLED` đang bật, `CELERY_BEAT_SCHEDULE` rỗng, tác vụ sync trả trạng thái bị chặn không retry và các lệnh CLI đồng bộ/làm giàu/CSV đều thoát ngay.)*
