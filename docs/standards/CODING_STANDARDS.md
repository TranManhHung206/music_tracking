# Coding Standards (`G-D05`, Backend & Frontend)

- **Doc ID:** `STD-COD`
- **Trạng thái:** `active`
- **Áp dụng cho:** Mã nguồn Backend (`backend/`, `scripts/`), Frontend (`frontend/src/`, `frontend/tests/`), và tài liệu quản lý (`docs/`, `.agents/`).

---

## 1. Chuẩn Định Dạng & Ngôn Ngữ (`G-D05`)

| Quy tắc | Phạm vi | Phương pháp kiểm chứng | Trạng thái |
| :--- | :--- | :--- | :--- |
| `PY-DOC-001` | Mọi hàm/phương thức Python (`def`, `async def`, method, nested function) thuộc mã nguồn quản lý phải có docstring. | Tự động (AST) qua `scripts/verification/format_check.py` | Bắt buộc cho code mới/sửa (`transition`) |
| `PY-DOC-002` | Docstring Python phải dùng tiếng Việt có dấu đầy đủ, **tối đa 80 từ** (tách theo khoảng trắng sau `inspect.cleandoc` và `strip`). | Tự động (đếm từ) + Manual review (ngữ nghĩa tiếng Việt) | Bắt buộc (`transition`) |
| `PY-CMT-001` | Comment mô tả logic/nghiệp vụ dùng tiếng Việt có dấu, giải thích *lý do* hoặc *ràng buộc* thay vì lặp code hiển nhiên. Giữ nguyên `# noqa`, `# type: ignore`, shebang. | Heuristic cảnh báo (`tokenize`) + Manual review | Bắt buộc (`advisory` tự động + review) |
| `FMT-EMOJI-001` | **Tuyệt đối cấm emoji** trong code, docstrings, comments, UI text, tài liệu, commit messages. Bảo toàn emoji trong dữ liệu người dùng thực tế hoặc ký hiệu kỹ thuật hợp lệ. | Tự động (Unicode regex không đánh đồng non-ASCII) | Bắt buộc (`blocking` với vi phạm mới) |

> **Giới hạn hiện tại (`M7-FORMAT`):** AST traversal trong `format_check.py` hiện chưa duyệt sâu vào các hàm lồng trong block điều kiện/try; nợ format cũ (`247` vi phạm) và nợ Ruff (`61` lỗi) được khóa không phát sinh thêm mới ở chế độ `transition` cho đến đợt cleanup riêng tại `M7-FORMAT`.

---

## 2. Backend Engineering Standards (`backend/`, `scripts/`)

1. **Phân tách trách nhiệm theo lớp (`Layered Architecture`):**
   - `models.py`: Schema, compound indexes và constraints (như `UniqueConstraint(fields=['user', 'played_at'])` trên `ListeningHistory`).
   - `serializers.py`: Kiểm tra input tại biên HTTP và vệ sinh payload output (tuyệt đối không lộ trường token).
   - `services/` & `services.py`: Chứa logic nghiệp vụ thuần túy (Spotify client, token encryption, ingestion, analytics aggregations, KNN, AI orchestration); **không** đặt truy vấn hoặc xử lý nặng trực tiếp trong `views.py`.
   - `views.py`: Tiếp nhận request, gọi serializer, ủy quyền cho service và trả HTTP status chuẩn.
   - `tasks.py`: Celery tasks ngắn gọn, có giới hạn retry, xử lý HTTP 429 (`Retry-After`).
2. **An toàn truy vấn & hiệu năng ORM:**
   - Dùng Django ORM với parameterized queries; **cấm** nối chuỗi SQL thô (`f"SELECT ..."` trong `.raw()`, `.execute()`, `.extra()`).
   - Dùng `select_related()` / `prefetch_related()` cho quan hệ lồng nhau và hàm tổng hợp cấp DB (`Avg`, `Count`, `ExtractHour`, `ExtractIsoWeekDay`) khi thống kê.
   - Endpoint phân tích cần đi qua cơ chế versioned cache (`analytics_ver:{user_id}`) để đảm bảo cách ly theo user; chỉnh sửa bất kỳ liên kết cache/timezone nào phải theo dõi `D07`/`D08` tại `M3`.
3. **Chất lượng Python & Typing:**
   - Tuân thủ PEP 8 (`line-length = 120` trong `pyproject.toml`), ưu tiên type hints ở lớp `services/` và `scripts/`.
   - Không bật auto-fix Ruff toàn repo trong các ticket sửa lỗi nhỏ; chỉ đảm bảo **0 lỗi Ruff mới** trên file thay đổi.

---

## 3. Frontend Engineering Standards (`frontend/`)

1. **Kiến trúc & Thẩm mỹ Dark Mode (`as-built`):**
   - Bảng màu chuẩn: nền `#0B0F17`, thẻ `#131B2E` (`border-slate-800`), điểm nhấn `#1DB954`. Dùng icon SVG chuẩn (`lucide-react`), không dùng emoji trong UI text.
   - Biểu đồ Recharts bọc trong `ResponsiveContainer` với Dark Tooltip; dùng `useMemo` cho dữ liệu Heatmap lớn; xuất thẻ chia sẻ `ShareableCard` dùng `html2canvas-pro` (tương thích Tailwind v4 `oklch`, `pixelRatio: 2`, 4 tỷ lệ `9:16`, `4:5`, `1:1`, `16:9`).
2. **Quản lý 4 trạng thái & Không tự fallback mock (`C-01`):**
   - Mọi màn hình/khu vực dữ liệu phải xử lý rõ: **Loading** (không chặn cây UI chính), **Empty** (mảng rỗng hoặc tài khoản mới không vỡ layout), **Error** (cô lập lỗi theo section kèm nút Thử lại), và **Success** (dùng `Array.isArray()`, `?.` phòng thủ null).
   - Trong phiên Live đã đăng nhập, **tuyệt đối không tự động rơi về `demoData`** khi API trả 401/429/5xx hoặc lỗi mạng. Chế độ Demo chỉ kích hoạt tường minh theo lựa chọn người dùng và phải gắn nhãn rõ.
3. **Type Safety (`G-D06`):**
   - Mọi payload từ Backend phải có interface TypeScript tương ứng; tránh lạm dụng `any`, `@ts-ignore` hoặc `!` ép kiểu.
   - **Trạng thái `as-built` vs `target`:** Hiện tại `frontend/tsconfig.tests.json` bật `"strict": true`, trong khi `frontend/tsconfig.app.json` **chưa bật `"strict": true`**. Migration strict toàn app là ticket riêng `M4-STRICT` thực hiện sau `M4-S3.1`; không bật hàng loạt trước hạn.
