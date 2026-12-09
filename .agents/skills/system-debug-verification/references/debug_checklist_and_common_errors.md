# SỔ TAY TRA CỨU LỖI PHỔ BIẾN & GIẢI PHÁP KHẮC PHỤC NHANH (DEBUG CHEATSHEET)
Tài liệu hướng dẫn chẩn đoán và xử lý nhanh các sự cố thường gặp trong dự án Music Analytics Dashboard.

---

## 1. NHÓM LỖI TYPESCRIPT & FRONTEND COMPILER

### Lỗi 1.1: TS6133: Variable is declared but its value is never read
* Hiện tượng: Lệnh `npm run build` (`tsc -b`) dừng lại và báo lỗi `TS6133: 'React' is declared but its value is never read` hoặc một biến/hàm import không được dùng.
* Nguyên nhân: File cấu hình `tsconfig.app.json` bật cờ `"noUnusedLocals": true` và `"noUnusedParameters": true`. Ngoài ra, React 19 sử dụng JSX Transform tự động nên không cần import biến `React` mặc định.
* Giải pháp xử lý ngay:
  1. Xóa bỏ import `React` mặc định, chỉ giữ lại named imports (ví dụ: `useState`, `useEffect`).
  2. Rà soát và xóa các biến, hàm, components đã import nhưng chưa dùng tới trong code.

### Lỗi 1.2: ESLint react-hooks/exhaustive-deps hoặc react-refresh
* Hiện tượng: `npm run lint` báo cảnh báo hoặc lỗi liên quan đến React Hooks dependencies hoặc export default.
* Nguyên nhân: `useEffect` hoặc `useCallback` thiếu biến phụ thuộc trong dependency array; hoặc file export đối tượng không phải là React Component đơn lẻ.
* Giải pháp xử lý ngay:
  1. Thêm đầy đủ biến phụ thuộc vào mảng dependency của hook, hoặc bọc hàm bằng `useCallback`.
  2. Đảm bảo file component TSX chỉ export một React component chính thức theo chuẩn Vite Fast Refresh.

### Lỗi 1.3: Giao diện Tailwind CSS v4 không nhận Style
* Hiện tượng: Các utility classes (như `bg-[#0B0F17]`, `text-[#1DB954]`) không có tác dụng trên giao diện.
* Nguyên nhân: Thiếu plugin `@tailwindcss/vite` trong `vite.config.ts`, hoặc file `src/index.css` thiếu dòng khai báo `@import "tailwindcss";`.
* Giải pháp xử lý ngay:
  1. Kiểm tra [frontend/vite.config.ts](../../../../frontend/vite.config.ts): Đảm bảo `plugins` chứa `[react(), tailwindcss()]`.
  2. Kiểm tra [frontend/src/index.css](../../../../frontend/src/index.css): Dòng đầu tiên bắt buộc là `@import "tailwindcss";`.

---

## 2. NHÓM LỖI BACKEND PYTHON & DJANGO ORM

### Lỗi 2.1: ModuleNotFoundError: No module named 'xyz'
* Hiện tượng: Chạy code Python báo thiếu thư viện (ví dụ: `cryptography`, `groq`, `spotipy`).
* Nguyên nhân: Thư viện mới chỉ được ghi trong tài liệu hoặc cài ở môi trường Python toàn cục, chưa có trong môi trường ảo `.venv` của dự án.
* Giải pháp xử lý ngay:
  1. Kích hoạt đúng interpreter: Luôn dùng đường dẫn `.\.venv\Scripts\python.exe` hoặc `.\.venv\Scripts\pip.exe`.
  2. Cài đặt thư viện: `.\.venv\Scripts\pip.exe install <package_name>`.
  3. Cập nhật ngay vào [requirements.txt](../../../../requirements.txt) (hoặc [requirements-dev.txt](../../../../requirements-dev.txt) nếu là công cụ dev/test).

### Lỗi 2.2: Django System Check Error / Reverse Accessor Clash
* Hiện tượng: Lệnh `python manage.py check` báo lỗi `fields.E304 / fields.E305: Reverse query name for 'xyz' clashes with reverse query name for 'abc'`.
* Nguyên nhân: Có hai trường ForeignKey liên kết tới cùng một Model đích nhưng không khai báo `related_name` tường minh.
* Giải pháp xử lý ngay:
  - Khai báo rõ ràng tham số `related_name='...'` cho từng trường ForeignKey trong `models.py`.

### Lỗi 2.3: UniqueConstraint Violation trong Ingestion Pipeline
* Hiện tượng: Tác vụ Celery cào dữ liệu báo lỗi `IntegrityError: UNIQUE constraint failed: tracker_listeninghistory.user_id, tracker_listeninghistory.played_at`.
* Nguyên nhân: Bài hát đã tồn tại trong database nhưng hệ thống vẫn thực hiện `create()` thay vì lọc trước.
* Giải pháp xử lý ngay:
  1. Luôn sử dụng `ListeningHistory.objects.bulk_create(records, ignore_conflicts=True)` để tự động bỏ qua các bản ghi trùng lặp.
  2. Lọc sơ bộ trong memory bằng `set` cặp `(user_id, played_at)` trước khi ghi vào Database.

### Lỗi 2.4: Fernet cryptography.fernet.InvalidToken
* Hiện tượng: Giải mã access_token của Spotify báo lỗi `InvalidToken`.
* Nguyên nhân: Khóa `FERNET_SECRET_KEY` trong `.env` bị thay đổi sau khi dữ liệu đã được mã hóa bằng khóa cũ, hoặc chuỗi cipher text bị cắt cụt.
* Giải pháp xử lý ngay:
  1. Kiểm tra biến `FERNET_SECRET_KEY` trong `backend/.env` cục bộ, đảm bảo là chuỗi base64 32-byte cố định.
  2. Trong môi trường test/dev, xóa dữ liệu token cũ và thực hiện đăng nhập lại nếu khóa mã hóa bị đổi mới.

---

## 3. NHÓM LỖI VI PHẠM QUY CHUẨN DỰ ÁN (AGENT GUARDRAILS)

### Lỗi 3.1: Vi phạm Quy tắc Không Dùng Emoji / Icon Ký Tự
* Hiện tượng: Mã nguồn, docstrings, commit message hoặc tài liệu markdown chứa emoji/icon (ví dụ: các biểu tượng tên lửa, cuốn sổ, dấu tick).
* Giải pháp xử lý ngay:
  - Loại bỏ hoàn toàn mọi emoji.
  - Sử dụng văn bản thuần túy hoặc mã định dạng chuẩn như `[OK]`, `[PASSED]`, `[FAILED]`, `[Giai đoạn X]`.
  - Trên giao diện Frontend, chỉ sử dụng icon SVG chính thống từ thư viện `lucide-react`.

### Lỗi 3.2: Lộ Bí Mật / API Key (Zero-Leakage Breach)
* Hiện tượng: Serializer trả về `encrypted_access_token` ra ngoài Client, hoặc token xuất hiện trong logs.
* Giải pháp xử lý ngay:
  1. Trong `serializers.py`, kiểm tra `Meta.exclude` hoặc danh sách `Meta.fields` để đảm bảo trường token không bao giờ được tuần tự hóa.
  2. Không in raw token ra `print()` hoặc logger của Celery.

---

## 4. NHÓM LỖI XÁC THỰC, UX FEEDBACK & MONOREPO DEPLOYMENT

### Lỗi 4.1: Unapplied Migrations trên DB thực tế do kiểm thử tự động tách biệt
* Hiện tượng: Django báo có unapplied migrations khi runserver dù toàn bộ test case đều pass.
* Nguyên nhân: `manage.py test` tự sinh database tạm để test; database phát triển chính `db.sqlite3` chưa từng chạy migrate.
* Giải pháp xử lý ngay:
  - Luôn chạy `python backend\manage.py migrate` từ thư mục gốc trước khi giao cho người dùng test.
  - Chú ý đường dẫn file trong cấu trúc Monorepo (`python backend\manage.py ...` thay vì `python manage.py ...`).

### Lỗi 4.2: Dữ liệu mẫu (Mock Data) che khuất trạng thái chưa xác thực
* Hiện tượng: Người dùng mở web thấy ngay Dashboard với user mẫu, bấm đăng xuất không thấy chuyển trang.
* Nguyên nhân: Khởi tạo state `user = MOCK_USER` và `api.getCurrentUser()` tự động fallback sang `MOCK_USER` khi dính 401.
* Giải pháp xử lý ngay:
  1. Khởi tạo `user = null`. Khi 401 thì xóa token và trả về `null`.
  2. Xây dựng Màn hình Chào mừng (Landing / LoginHero) riêng biệt khi `!user && !isDemoMode`.
  3. Chỉ kích hoạt Mock Data khi người dùng chủ động bấm vào nút "Xem thử Chế độ Demo".

### Lỗi 4.3: Nuốt lỗi ở API Layer làm tê liệt phản hồi tương tác (Silent Actions)
* Hiện tượng: Bấm nút "Đồng bộ" hay "Logout" nhưng màn hình không có bất kỳ phản hồi nào.
* Nguyên nhân: Hàm gọi API trong service nuốt chửng lỗi (silent catch), không ném exception và không có hệ thống Toast notification trên giao diện.
* Giải pháp xử lý ngay:
  1. Tích hợp Toast notification container hỗ trợ 4 trạng thái: Success, Error, Warning, Info.
  2. Hiển thị loading spinner trên nút tương tác bất đồng bộ.
  3. Kiểm tra điều kiện ở client (nếu đang ở Demo Mode mà bấm Đồng bộ thì hiện Toast cảnh báo yêu cầu đăng nhập tài khoản thật).

### Lỗi 4.4: Lệch pha cơ chế xác thực Token giữa SPA Frontend và REST Backend (`C-06`)
* Hiện tượng: Spotify OAuth callback thành công về Django nhưng Frontend React không duy trì được phiên đăng nhập.
* Nguyên nhân: Backend dùng Session Cookie bị giới hạn bởi sự sai khác giữa `localhost` và `127.0.0.1` cùng chính sách CORS / SameSite, hoặc nếu truyền thẳng auth token trên query URL sẽ làm lộ token qua lịch sử trình duyệt/referer.
* Giải pháp hiện hành (xem `backend/users/views.py` và `frontend/src/hooks/useAuthSession.ts`):
  1. Sử dụng DRF Token Authentication (`rest_framework.authtoken`) kết hợp custom `BearerOrTokenAuthentication` chấp nhận cả `Token <key>` và `Bearer <key>`.
  2. Sau khi xác thực Spotify ở backend, cấp mã trao đổi một lần `exchange_code` (TTL 60 giây trong cache) và redirect về Frontend: `<FRONTEND_URL>/?exchange_code=<exchange_code>&auth_success=true` (tuyệt đối không đưa DRF token lên URL).
  3. Frontend gọi `POST /api/users/spotify/exchange/` để đổi `exchange_code` lấy DRF token, lưu vào storage và xóa query param khỏi URL.
  4. Lưu ý lộ trình `M3-S1.3`: cơ chế tiêu thụ `exchange_code` một lần trên cache hiện đang trong kế hoạch nâng cấp sang atomic consume trên backend được hỗ trợ.

### Lỗi 4.5: React 19 ESLint react-hooks/set-state-in-effect
* Hiện tượng: `npm run lint` báo lỗi cấm gọi `setState` đồng bộ trực tiếp ở top-level của thân hàm `useEffect`.
* Giải pháp xử lý ngay:
  - Chỉ gọi `setState` bên trong các async callback (như `.then()` của Promise hoặc hàm `async` nội bộ với cleanup flag `isCancelled`).
