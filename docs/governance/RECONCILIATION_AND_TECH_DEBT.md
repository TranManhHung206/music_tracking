# Reconciliation Records, Remaining Limitations & Technical Debt

- **Doc ID:** `GOV-RTD`
- **Trạng thái:** `active`
- **Chủ sở hữu:** Project Owner

---

## 1. Hồ Sơ Đối Soát Với Mã Nguồn (`REC-01`–`REC-05`)

| Record ID | Khác biệt từ tài liệu lịch sử | Thực tế đã xác minh trong repository | Milestone xử lý |
| :--- | :--- | :--- | :--- |
| `REC-01` | Tài liệu cũ ghi Codebase RAG dùng `LanceDB`. | Implementation thật dùng **ChromaDB + BM25** (`backend/ai_engine/services/rag/vectorstore/chroma_store.py`, `bm25_store.py`, `chromadb>=1.5.0`). | `M5-S5.1`, `M5-AI-SYNC` |
| `REC-02` | Audit cũ ghi RAG golden dataset có 15 câu. | `backend/ai_engine/evals/golden_dataset.json` hiện chứa **20 cases** (`Q01`–`Q20`). | `M6-S6.1` |
| `REC-03` | Baseline eval cũ chỉ đánh giá `14` mẫu. | `eval_results.json` chưa bao phủ đủ 20 cases; cần hiệu chỉnh ground truth và thước đo mới. | `M6-S6.1` |
| `REC-04` | Hai công thức chuẩn hóa `tempo` song song. | Analytics Radar dùng `min(max(tempo / 200.0, 0.0), 1.0)`; AI KNN dùng `(tempo - 40.0) / 180.0`. Chưa mặc định là bug; đánh giá theo ngữ nghĩa miền qua `D08`. | `M3-S2.6`, `M6-S7.2` |
| `REC-05` | Tài liệu cũ nhắc bản vá chưa commit trước chương trình. | PR #22 (`12d65fb`) và tiếp theo là PR #23–#25 (`2acd70ad`) đã merge vào `main`; thành phần tiền M0 thuộc baseline khởi đầu. | Đã đóng tại `M0`–`M1` |

---

## 2. Trạng Thái Theo Dõi Xung Đột Chỉ Thị (`C-01`–`C-12`)

| ID | Vấn đề gốc | Trạng thái sau M1/M2 | Hướng xử lý tiếp theo |
| :--- | :--- | :--- | :--- |
| `C-01` | Silent mock fallback khi API lỗi ở phiên live | `mitigated` (quy tắc đã cấm; chờ runtime FE tests) | `M4-S3.4`, `M4-S3.5` |
| `C-02` | Quy định lập kế hoạch vs báo cáo hoàn thành | `mitigated` (chuẩn hóa trong `DEVELOPMENT_WORKFLOW.md` & `.agents/workflows/`) | `M7-SKILLS` |
| `C-03` | Tên biến Fernet (`FERNET_SECRET_KEY`) | `partially_resolved` (scanner, `.env.example`, runbook đã đồng bộ) | `M3-S1-SYNC` |
| `C-04` | Tên biến Django (`SECRET_KEY`) | `partially_resolved` (scanner và `.env.example` đã chuẩn hóa) | `M3-S1.5` (production fail-fast) |
| `C-05` | Hai công thức chuẩn hóa `tempo` | `pending_decision` (`D08`) | `M3-S2.6`, `M3-S2-SYNC` |
| `C-06` | OAuth `?token=` cũ vs `exchange_code` | `partially_resolved` (runbook/skills đã gắn cảnh báo; chờ atomic consume) | `M3-S1.3`, `M4-S3.3` |
| `C-07` | Đồng bộ host `127.0.0.1` vs `localhost` ở `SPOTIFY_REDIRECT_URI` | `mitigated` (`README.md`, `.env.example`, `LOCAL_DEVELOPMENT.md` đã thống nhất) | `M3-S1-SYNC` |
| `C-08` | Đa AI provider vs ép `GROQ_API_KEY` | `partially_resolved` (deterministic gates chạy offline không cần key thật) | `M5-S4.2`, `M6-EVAL` |
| `C-09` | `html2canvas` cũ vs `html2canvas-pro` | `partially_resolved` (skill references đã sửa chú thích) | `M4-FE-SYNC`, `M5-S5.3` |
| `C-10` | Chuẩn docstring tiếng Việt 80 từ và cấm emoji (`G-D05`) | `partially_resolved` (`format_check.py` khóa `0` vi phạm mới) | `M7-FORMAT` |
| `C-11` | TypeScript `strict: true` (`G-D06`) | `deferred` (chỉ bật ở `tsconfig.tests.json`) | `M4-STRICT` (sau `M4-S3.1`) |
| `C-12` | Tin chuỗi `"PASSED"` thay cho exit code & artifacts | `partially_resolved` (`scripts/verify.py` fail-closed + JSON schema) | `M7-G3.4` (harness CLI migration) |

---

## 3. Hạn Chế Chuyển Tiếp Từ M1 Sang `M3`–`M7`

- **Verification tooling (`M7-FORMAT`):** AST traversal trong `format_check.py` chưa duyệt sâu toàn bộ control-flow blocks (ví dụ hàm lồng bên trong `if`/`try`); phát hiện emoji mới theo từng dòng thay vì đếm từng ký tự emoji; còn tồn đọng `247` vi phạm format cũ và `61` lỗi Ruff cũ.
- **Harness migration (`M7-G3.4`):** `.agents/harness/` hiện vẫn là mã thử nghiệm độc lập (`experimental / unwired`), chưa hợp nhất phần tái sử dụng vào `scripts/verify.py`.
- **Network isolation (`M3`):** `NetworkGuard` ở M1 là rào chắn cấp Python socket cho test deterministic, không phải sandbox hệ điều hành.
- **Python dependency reproducibility & lockfile strategy (`M6` / `M6B`):** `requirements.txt` và `requirements-dev.txt` hiện dùng cận dưới (`>=`) và tự động áp dụng `-c requirements-security-constraints.txt` cho các phụ thuộc bắc cầu đã biết lỗ hổng; chiến lược khóa phiên bản đầy đủ (Python lockfile / hash pinning để hỗ trợ reproducible builds và Dependabot `pip` coverage) được giữ tại nợ kỹ thuật của giai đoạn `M6` (`M6B`) nhằm không thay đổi kiến trúc quản lý gói trong đợt bảo trì giữa `M2` và `M3`.
- **Bảo mật runtime & độ phủ (`M3`–`M6`):** Kiểm toán phân quyền endpoint hiện ở mức tĩnh; runtime authorization (`M3`), Frontend runtime tests (`M4`, hiện line coverage `2.79%`), semantic RAG eval trên ONNX thật (`M6`) và production readiness (`M6B`) chưa thực hiện.

---

## 4. Technical Debt: Phân Loại Nghệ Sĩ (`backend/analytics/data/vietnamese_artist.csv`)

- **Quan sát hiện trạng:**
  - Tệp hiện phân loại dựa thuần trên tên nghệ sĩ và nhãn nhị phân `is_vpop` (`0`/`1`).
  - Cần bổ sung và gán nhãn thủ công định kỳ khi xuất hiện nghệ sĩ mới.
  - Chưa phân biệt đầy đủ giữa xuất xứ nghệ sĩ (`artist origin`), thể loại âm nhạc (`music genre`) và bối cảnh/cộng đồng âm nhạc (`music scene`).
  - Chưa có phân giải định danh thực thể (`entity resolution`) theo `Spotify Artist ID` (có nguy cơ trùng tên nghệ sĩ).
- **Hướng đề xuất tương lai (`proposed_future_extension`, chưa phê duyệt triển khai):**
  - *Music Metadata Enrichment Engine* sử dụng metadata có cấu trúc, entity resolution theo ID, provenance và cơ chế manual override.
- **Phạm vi tại M2:** Chỉ ghi nhận nợ kỹ thuật và hướng nghiên cứu PoC; **không** thay đổi schema CSV, **không** tích hợp MusicBrainz/Wikidata và **không** triển khai enrichment engine trong `M2`.

---

## 5. Hồ Sơ Chấp Nhận Rủi Ro Tồn Dư Bảo Mật Phụ Thuộc (`Residual Risk Acceptance Records`)

### `RR-DEP-01`: `chromadb==1.5.9` (Codebase RAG Vector Store)

- **Trạng thái:** **`open — temporarily accepted residual risk`** (không đánh dấu `fixed`, không dismiss advisories, không thay thế vector database trong đợt bảo trì giữa `M2` và `M3`).
- **Gói và phiên bản bị ảnh hưởng:** `chromadb==1.5.9` (khai báo trực tiếp `chromadb>=1.5.0` trong `requirements.txt`).
- **Advisory IDs (chưa có bản vá upstream tại GitHub Advisory Database):**
  - `CVE-2026-45829` (`GHSA-f4j7-r4q5-qw2c`, Critical) — pre-authentication code injection qua Chroma HTTP API v2 `/api/v2/tenants/{tenant}/databases/{db}/collections` khi cấu hình model repository kèm `trust_remote_code=true`.
  - `CVE-2026-45833` (`GHSA-36p7-vc44-83pf`, Critical) — code injection qua Chroma HTTP API v2 `/api/v2/tenants/.../collections/{collection_id}` khi cập nhật collection với `trust_remote_code=true`.
  - `CVE-2026-45831` (`GHSA-xph7-9rjv-w5fr`, High) — `SimpleRBACAuthorizationProvider` thiếu kiểm tra phạm vi tenant/database/collection.
  - `CVE-2026-45830` (`GHSA-2wm9-hf6c-p5cr`, High) — thiếu kiểm tra phân quyền giữa các tenant trên Chroma HTTP server multi-tenant.
- **Đánh giá phơi bày dựa trên mã nguồn (`Source-Backed Exposure Assessment`):**
  - `backend/ai_engine/services/rag/vectorstore/chroma_store.py` chỉ khởi tạo `chromadb.PersistentClient(path=...)` trỏ về `backend/ai_engine/data/chroma_db` (`config.py`) hoặc `chromadb.EphemeralClient()` cho kiểm thử; toàn bộ codebase không khởi tạo `chromadb.HttpClient` và không vận hành Chroma HTTP server độc lập.
  - Hàm embedding và tên collection được cố định nội bộ (`DefaultEmbeddingFunction()` cho runtime và collection `"music_tracking_codebase"`); không có endpoint hay tham số người dùng nào truyền được `embedding_function`, `model_name`, `trust_remote_code`, tenant ID hoặc collection name vào ChromaDB.
  - Các đường truy cập từ Django API (`backend/ai_engine/urls.py`, `views.py`, `serializers.py`) gồm `POST /api/ai/codebase/index/` (`[IsAuthenticated, IsAdminUser]`, chỉ nạp từ strict allowlist `backend/**/*.py` + `README.md` trong `pipeline.py`), `POST /api/ai/codebase/query/` và `POST /api/ai/assistant/query/` (`IsAuthenticated`, ràng buộc chiều dài/enum qua serializer và `inspect_user_query_security`). Chính sách phân quyền chi tiết cho `codebase/query/` (`D02`) vẫn ở trạng thái `pending` để xử lý đúng phạm vi tại `M3-S1.2`.
  - Hệ thống hiện vận hành ở phạm vi `local/dev only` (`127.0.0.1:8000` theo `PROJECT_STATE.md`). Không mặc định embedded mode triệt tiêu hoàn toàn rủi ro nếu kiến trúc thay đổi.
- **Biện pháp giảm thiểu bắt buộc hiện hành (`Existing Mitigations & Conditions`):**
  1. Chỉ sử dụng `PersistentClient` / `EphemeralClient` nhúng cục bộ; nghiêm cấm mở ChromaDB HTTP server hoặc dùng `HttpClient` kết nối tới dịch vụ từ xa.
  2. Không cho phép dữ liệu không tin cậy điều khiển cấu hình embedding, model repository hoặc collection của ChromaDB.
  3. Bảo toàn strict allowlist và lọc bí mật trong `IngestionPipeline` (`backend/**/*.py` và `README.md` gốc).
  4. Giữ `D02` ở trạng thái `pending` và giải quyết triệt để phân quyền endpoint RAG tại `M3-S1.2`.
- **Phê duyệt & Lịch rà soát:**
  - **Owner approval:** Project Owner phê duyệt ngày `2026-12-10` (Dependency Security Remediation Final Closure).
  - **Review date:** `2026-12-10`.
  - **Reassessment triggers:** (1) ngay khi ChromaDB phát hành bản vá upstream cho bất kỳ CVE nào nêu trên; (2) khi thay đổi kiến trúc vector store hoặc embedding tại `M5`; (3) trước bất kỳ triển khai công khai hoặc non-local (`public deployment` / `M6B`) nào.
