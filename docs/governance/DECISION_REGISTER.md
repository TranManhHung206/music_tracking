# Decision Register — MusicTrack

- **Doc ID:** `GOV-DEC`
- **Trạng thái:** `active`
- **Chủ sở hữu quyết định:** Project Owner

---

## 1. Quyết Định Quản Trị Đã Phê Duyệt (`G-D01`–`G-D07`)

| ID | Nội dung đã phê duyệt | Trạng thái | Áp dụng chính | Ràng buộc bắt buộc |
| :--- | :--- | :--- | :--- | :--- |
| **G-D01** | Track `docs/` và `.agents/` đã tinh gọn, rà soát sạch bí mật vào Git; giữ kho lưu trữ riêng của Owner (`owner-local reference`) trong `.gitignore`. | `approved` | `M1-TRACK`, `M2-G2.5`, `M7-CLOSE` | Kiểm visibility, staged diff, secret scan và RAG exclusion trước khi track; không blanket unignore. |
| **G-D02** | Tái cấu trúc `.agents/harness/` thành canonical verification CLI dùng cho pre-commit/CI (không tạo runner thứ hai; migrate logic hữu ích tại `M7`). | `approved` | `M1-VERIFY`, `M7-G3.4` | Không tuyên bố CLI là runtime tool interception hoặc sandbox hệ điều hành. |
| **G-D03** | Đổi tên `requirement.txt` thành `requirements.txt` độc lập và đồng bộ toàn bộ tài liệu/script sử dụng. | `approved` | `M1-RENAME` (đã hoàn tất) | Giữ nguyên dependency trừ khi có ticket riêng. |
| **G-D04** | Chính thức deprecate và gỡ bỏ `/api/analytics/bar-chart-race/`, đồng bộ contract tests và skill examples. | `approved` | `M6-LEGACY` (hoặc sớm hơn nếu Owner duyệt) | Xác nhận consumer/migration notice và chạy regression khi gỡ; tách biệt với legacy RAG. |
| **G-D05** | Hàm Python mới/sửa có docstring tiếng Việt có dấu đầy đủ tối đa 80 từ; comment mô tả logic/nghiệp vụ dùng tiếng Việt có dấu; cấm emoji trong các nguồn do dự án quản lý. | `approved` | `M1-FORMAT`, `STD-COD`, `M7-FORMAT` | Bảo toàn dữ liệu người dùng và ký hiệu kỹ thuật; giữ transition `0` vi phạm mới trước khi dọn nợ cũ tại `M7-FORMAT`. |
| **G-D06** | Migration TypeScript `strict: true` trong `frontend/tsconfig.app.json` là ticket riêng sau khi hoàn thành nền tảng runtime tests Frontend. | `approved` | `M4-STRICT` (sau `M4-S3.1`) | Không bật strict hàng loạt sớm hoặc dùng `any` / `@ts-ignore` để ép pass. |
| **G-D07** | Mặc định chạy offline/mocked cho deterministic tests và quality gates; live AI evaluation tách riêng. | `approved` | `M1-NET`, `M1-VERIFY`, `M6-EVAL` | Không yêu cầu LLM API key trả phí trong deterministic profile. |

---

## 2. Quyết Định M2 Đã Phê Duyệt Bổ Sung (2026-12-09)

- **M2-DEC-01:** Chuyển `.agents/GOVERNANCE_STATE.md` thành pointer ngắn trỏ tới `docs/governance/` sau khi migration xong, không duy trì hai bộ trạng thái song song.
- **M2-DEC-02:** Mở rộng `scripts/verification/format_check.py`, `security_check.py` và regression tests để kiểm tra các tài liệu governance mới (`docs/` và curated `.agents/`), giữ `owner_md/` ngoài phạm vi quét.
- **M2-DEC-03:** Bổ sung `"docs"` vào `EXCLUDED_DIR_NAMES` trong `IngestionPipeline` và test ranh giới RAG ingestion cho cả `run()` và `chunk_single_file()`.

### 2.1 Quyết Định Bảo Trì Bảo Mật Phụ Thuộc (2026-12-10)

- **DEP-DEC-01 (`cryptography>=50.0.2,<51.0.0`):** Phê duyệt nâng `cryptography` từ `49.0.0` lên nhánh `50.x` (`>=50.0.2,<51.0.0`) để xử lý `CVE-2026-69247` (`GHSA-g6cj-pr64-35w5`); cận trên `<51.0.0` là giới hạn phạm vi của đợt nâng cấp đã duyệt này, không phải giới hạn vĩnh viễn.
- **DEP-DEC-02 (`chromadb==1.5.9` Residual Risk):** Tạm thời chấp nhận residual risk với trạng thái `open — temporarily accepted residual risk` cho `CVE-2026-45829`, `CVE-2026-45833`, `CVE-2026-45831`, `CVE-2026-45830` trong kiến trúc `local/dev only` dùng embedded `PersistentClient`/`EphemeralClient` (chi tiết hồ sơ và điều kiện kích hoạt đánh giá lại tại [RECONCILIATION_AND_TECH_DEBT.md](RECONCILIATION_AND_TECH_DEBT.md#L62); giữ `D02` `pending` cho `M3-S1.2`).
- **DEP-DEC-03 (`requirements-security-constraints.txt`):** Duy trì tệp ràng buộc bảo mật phụ thuộc bắc cầu và nhúng trực tiếp `-c requirements-security-constraints.txt` vào `requirements.txt` cho đến khi triển khai chiến lược Python dependency reproducibility / lockfile tại `M6B`.

### 2.2 Quyết Định Biện Pháp Giảm Rủi Ro Đồng Bộ Spotify (2026-12-27)

- **SPC-WP01a (Lát 1a — `approved`):** Project Owner phê duyệt triển khai cờ chặn mặc định bật `SPOTIFY_CONTAINMENT_ENABLED` (chỉ `false`/`0` mới tắt; đọc lúc chạy qua `backend/config/containment.py`) để tạm khóa đồng bộ Spotify, làm giàu Deezer/iTunes, ước lượng heuristic và ghi thêm nghệ sĩ vào CSV tại API/thread/Celery/CLI/tầng service trong khi giữ nguyên đăng nhập, đăng xuất, ngắt kết nối và xóa phiên. Đồng thời phê duyệt gỡ vĩnh viễn `/v1/audio-features`, cập nhật token refresh có điều kiện (chấp nhận giới hạn không thêm cột generation), dừng ngay không retry/sleep khi gặp HTTP 429 `QUOTA_EXCEEDED`, thu gọn `REQUIRED_SCOPES` còn `user-read-recently-played`, đặt `User-Agent: MusicTrack/1.0` và bỏ `response.text` khỏi lỗi/log OAuth. Đây là biện pháp giảm rủi ro; tiến độ dự án giữ nguyên `24/81`, `M3` `0/17`, `M3-ENV` chưa accepted và `D01`–`D11` giữ nguyên trạng thái.
- **SPC-WP01b (Lát 1b — `approved`):** Project Owner phê duyệt mở rộng cùng cờ `SPOTIFY_CONTAINMENT_ENABLED` (qua `SpotifyFeatureContainmentMixin`, `ensure_spotify_feature_allowed`, `ensure_llm_egress_allowed` trong `backend/config/containment.py`) để tạm ngưng toàn bộ 10 endpoint `/api/analytics/` (kể cả `top-tracks` và `top-artists`), 8 endpoint `/api/ai/` (trừ `assistant/session/clear/`), 19 hàm dịch vụ phân tích/AI, mọi đường gửi LLM (kể cả `try_extract_artist_params_with_llm`), khởi tạo/truy vấn/lập chỉ mục RAG, `evals/run_eval.py` và 3 hàm ghi bộ nhớ trợ lý (`clear_session` luôn hoạt động). Giữ nguyên `tracker/history/`, `tracker/status/`, luồng xác thực và Django Admin; trả 401/403 trước 503. Đây là biện pháp giảm rủi ro; tiến độ giữ nguyên `24/81`, `M3` `0/17`, `M3-ENV` chưa accepted và `D01`, `D02` vẫn `pending`.

---

## 3. Quyết Định Stabilization Đang Chờ / Một Phần (`D01`–`D11`)

> Không agent nào được tự ý phê duyệt hoặc coi các quyết định `pending` dưới đây là đã chốt.

| ID | Nội dung cần quyết định | Gate yêu cầu trước | Trạng thái hiện tại |
| :--- | :--- | :--- | :--- |
| **D01** | Chính sách KNN catalog (personal-only vs shared catalog có kiểm soát) | `M3-S1.1` | `pending` |
| **D02** | Chính sách Direct RAG endpoint (`codebase/query/`: staff-only / retire / sanitized) | `M3-S1.2` | `pending` |
| **D03** | Deployment target được hỗ trợ (DB/cache/broker) và semantics multi-worker | `M3-ENV`, `M3-S1.3`, `M3-S2.1` | `pending` |
| **D04** | Semantics logout/disconnect, lưu giữ lịch sử/cache/session và credential lifecycle | `M3-S1.4` | `pending` |
| **D05** | API validation defaults, bounds/clamp và error envelope thống nhất | `M3-S2.5` | `pending` |
| **D06** | Listening event identity, deduplication, retry và timestamp collision | `M3-S2.2` | `pending` |
| **D07** | Freshness contract của Analytics, Facts, Persona, Assistant và KNN | `M3-S2.4` | `pending` |
| **D08** | Analytics semantics (timezone fallback, ISO boundaries, duration, multi-artist/genre, provenance, tempo domain) | `M3-S2.3`, `M3-S2.6` | `pending` |
| **D09** | AI schema semantics (`mood_distribution` sum 100 vs independent) và cooldown scope | `M5-S4.1`, `M5-S4.2` | `pending` |
| **D10** | Anti-abuse throttling, quotas và budget đánh giá model/tool/eval | `M3-S1.5`, `M6-EVAL` | `pending` |
| **D11** | API lifecycle: `/api/analytics/bar-chart-race/` và legacy RAG | `M3-S1.2`, `M6-LEGACY` | `partially decided` (`G-D04` đã quyết định loại bỏ `bar-chart-race`; timing/consumer window và phần legacy RAG vẫn `pending`) |
