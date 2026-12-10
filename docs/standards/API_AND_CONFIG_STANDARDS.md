# API Design, Configuration & Data Assets Standards

- **Doc ID:** `STD-API`
- **Trạng thái:** `active`
- **Ràng buộc:** Không tự ý thay đổi API contract hoặc behavior sản phẩm ngoài ticket được duyệt.

---

## 1. Thiết Kế API & Tương Thích (`API Design & Compatibility`)

1. **Kiểm tra hợp lệ & ranh giới tham số:**
   - Mọi input người dùng (query params `limit`, `top_k`, ngày/chu kỳ, `session_id`, payload JSON) phải được validate qua DRF Serializer hoặc bộ kiểm tra biên rõ ràng, trả mã `400` thay vì lỗi `500`.
   - Các chuẩn mặc định clamp/bounds và cấu trúc error envelope thống nhất (`D05`) đang ở trạng thái `pending` và sẽ triển khai đồng bộ tại `M3-S2.5` + `M5-S5.2`.
2. **Tương thích & chính sách loại bỏ (`Deprecation Policy`):**
   - Không tự ý đổi shape JSON hoặc xóa field đang được `frontend/src/types/` sử dụng khi chưa kiểm tra toàn bộ consumer và cập nhật contract tests.
   - **Endpoint kế thừa `/api/analytics/bar-chart-race/`:** Đã chốt loại bỏ theo `G-D04` (`D11` `partially decided`), nhưng **vẫn giữ nguyên tại `M2`** cho đến khi Owner chốt cửa sổ chuyển tiếp và thực hiện gỡ tại `M6-LEGACY`.
3. **Phân biệt `as-built` và `target`:**
   - Mọi tài liệu/skill phải phản ánh đúng 28 API routes đang tồn tại; không mô tả tính năng chưa vá (như atomic consume OAuth `M3-S1.3` hay endpoint removal `M6-LEGACY`) là đã hoàn tất.

---

## 2. Cấu Hình, Phụ Thuộc & Ranh Giới Môi Trường

1. **Tệp phụ thuộc chính thức (`G-D03`):**
   - Python runtime: `requirements.txt` (thư mục gốc).
   - Python dev/verification tools (`coverage`, `ruff`): `requirements-dev.txt`.
   - Python transitive security constraints: `requirements-security-constraints.txt` (ràng buộc phiên bản tối thiểu an toàn cho phụ thuộc bắc cầu, được áp dụng tự động qua chỉ thị `-c requirements-security-constraints.txt` bên trong `requirements.txt`).
   - Frontend: `frontend/package.json` và `frontend/package-lock.json` (`npm ci`).
   - Không tự ý nâng cấp phiên bản hoặc thêm thư viện ngoài ticket được duyệt.
2. **Mẫu biến môi trường & tách biệt `dev` / `test` / `prod`:**
   - Toàn bộ biến cấu hình Backend khai báo tại [../../backend/.env.example](../../backend/.env.example), nạp runtime qua `backend/.env` (bị `.gitignore` chặn).
   - Tên khóa chính thức trong code: `SECRET_KEY`, `FERNET_SECRET_KEY`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI` (mặc định `http://127.0.0.1:8000/api/users/spotify/callback/`, phải khớp tuyệt đối host với Spotify Dashboard).
   - **Đa AI Provider:** `AI_PROVIDER` (`openai_compatible` | `groq` | `gemini`) cùng `AI_USER_COOLDOWN_SECONDS`, `LLM_TIMEOUT_SECONDS`. Deterministic test suite dùng [../../backend/config/settings_test.py](../../backend/config/settings_test.py) (`:memory:` SQLite, `LocMemCache`, khóa giả lập, không đòi LLM key thật).
   - Môi trường Frontend chỉ được phép đọc biến công khai tiền tố `VITE_*` (`VITE_API_URL`), tuyệt đối không chứa secret.
3. **Chính sách bảo trì & an toàn phụ thuộc (`Dependency Maintenance Policy`):**
   - **Ưu tiên theo rủi ro thực tế:** Xếp hạng ưu tiên dựa trên mức độ nghiêm trọng (`severity`), khả năng khai thác (`exploitability`), mức độ phơi bày (`exposure`) và ngữ cảnh thực thi (`execution context`); **không** mặc định `devDependencies` có rủi ro thấp hơn `runtime dependencies`.
   - **Không auto-merge vô điều kiện:** Mọi PR cập nhật phụ thuộc (bao gồm Dependabot) phải được rà soát `package.json`/`package-lock.json` hoặc `requirements*.txt`, kiểm tra chồng chéo, và chạy kiểm định lại trên baseline `main` hiện hành trước khi hợp nhất; không dùng kết quả CI cũ làm bằng chứng duy nhất.
   - **Plan-first cho nâng cấp Major / Breaking:** Nâng cấp major version hoặc thay đổi công cụ build, linter, runtime cốt lõi phải trình kế hoạch kèm đánh giá tương thích và chờ Project Owner phê duyệt trước khi triển khai.
   - **Bằng chứng kiểm chứng theo hệ sinh thái:** Sử dụng công cụ kiểm toán advisory phù hợp với từng ecosystem (`npm ci`, `npm audit`, `npm audit --omit=dev` cho JavaScript; công cụ advisory audit tương ứng cho Python), kiểm tra tương thích nền tảng (bao gồm Windows khi thay đổi shell/build tooling), xác nhận không xảy ra downgrade ngoài dự kiến và chạy `scripts/verify.py --profile deterministic`. Tuyệt đối không dùng `npm audit fix --force`.
   - **Quy tắc Dismiss / Defer:** Không tự ý bỏ qua cảnh báo bảo mật; mọi quyết định dismiss hoặc trì hoãn đều phải ghi rõ lý do kỹ thuật, bằng chứng đường dẫn phụ thuộc và đánh giá rủi ro tồn dư được Project Owner chấp thuận.

---

## 3. Tài Sản Dữ Liệu & Chính Sách Sao Lưu

1. **Tệp dữ liệu cục bộ (`gitignored`):**
   - Cơ sở dữ liệu SQLite dev (`backend/db.sqlite3`), bản sao lưu (`db.sqlite3.merged_bak`), và chỉ mục RAG build cục bộ (`backend/ai_engine/data/chroma_db/`, `bm25_index.pkl`) nằm ngoài Git và không được xóa hàng loạt hoặc đưa lên repository công khai.
2. **Tệp phân loại nghệ sĩ (`backend/analytics/data/vietnamese_artist.csv`):**
   - Thuộc dữ liệu tracked của dự án; mọi thay đổi cần giữ định dạng 3 cột chuẩn và bảo toàn dữ liệu hiện có của Project Owner. Nợ kỹ thuật về entity resolution được theo dõi tại [RECONCILIATION_AND_TECH_DEBT.md](../governance/RECONCILIATION_AND_TECH_DEBT.md).
3. **Tái lập RAG index cục bộ (`as-built`):**
   - Dùng `POST /api/ai/codebase/index/` với tài khoản `is_staff=True` hoặc script eval nội bộ khi môi trường cần index mới; giữ nguyên allowlist chỉ quét mã Backend và root `README.md`.
