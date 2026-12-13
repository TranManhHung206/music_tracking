# Integrated Backlog Summary (`M0`–`M7`)

- **Doc ID:** `GOV-BKL`
- **Trạng thái:** `active`
- **Nguyên tắc điều phối:** `Two Master Plans — One Integrated Backlog — One Execution Workflow` (`81` canonical tasks).

---

## 1. Tổng Quan Tiến Độ Theo Milestone

| Milestone | Mục tiêu chính | Số tasks | Trạng thái | Phụ thuộc chính |
| :--- | :--- | :---: | :--- | :--- |
| **M0** | Governance Emergency Cleanup (`M0-BASE`–`M0-EXIT`) | `5` | **`accepted`** (`5/5`) | Baseline reconciliation |
| **M1** | Unified Engineering Foundation (`M1-BASE`–`M1-EXIT`) | `11` | **`accepted`** (`11/11`) | `M0-EXIT` |
| **M2** | Minimum Viable Engineering Governance (`M2-CHARTER`–`M2-EXIT`) | `8` | **`accepted`** (`8/8`) | `M1-EXIT` |
| **M3** | Security & Data Integrity (M3A: `9`, M3B: `8`) | `17` | `planning` (`0/17`) | `M1`, `M2`, `D01`–`D08`, `D10` theo từng gate |
| **M4** | Frontend Reliability & Standards (`M4-S3.1`–`M4-EXIT`, gồm `M4-STRICT`) | `9` | `pending` | `M1`, `M3B-EXIT` |
| **M5** | AI Reliability & System Integration (M5A: `7`, M5B: `5`) | `12` | `pending` | `M1`, `M3`, `M4` (M5B), `D09` |
| **M6** | Evaluation & Production Readiness (M6A: `5`, M6B: `7`, gồm `M6-LEGACY`) | `12` | `pending` | `M3`–`M5`, `G-D04`, `G-D07` |
| **M7** | Governance Consolidation & Handoff (`M7-G3.4`, `M7-FORMAT`, `M7-HANDBOOK`, `M7-SKILLS`, `M7-ANTIDRIFT`, `M7-AGENT-QA`, `M7-CLOSE`) | `7` | `pending` | `M6B-EXIT` (một số mục độc lập có thể làm sớm khi duyệt) |

- **Tổng tiến độ đã nghiệm thu:** `24/81` canonical tasks (`M0`: `5/5`, `M1`: `11/11`, `M2`: `8/8`; `M3` `planning`, `M4`–`M7` `pending`).
- **Baseline sau maintenance:** PR #35 merge `79e79e45` đã được Owner chấp nhận, post-merge integration verified; M2 acceptance vẫn là PR #33 `13c8892d`. Ongoing dependency findings và alert-state reconciliation được theo dõi riêng, không đảo ngược acceptance hoặc đặt zero-advisory gate cho toàn M3; maintenance không tăng `81` task. Xem [PROJECT_STATE.md](PROJECT_STATE.md#31-dependency-maintenance--reconciliation-sau-pr-35).
- **M3 scope reconciliation:** `17/17` IDs khớp Integrated Execution Plan §9.1–9.2 và Stabilization Plan S1/S2; nguồn, dependencies, acceptance không thay đổi. Chỉ chuẩn bị Decision Brief/kế hoạch `M3A` (`9` tasks), `M3B` (`8`) đối chiếu cấp cao; cả hai chưa triển khai. `D01`/`D02`/`D03`/`D04`/`D10` vẫn pending, `D11` partially decided; review kế hoạch không phải nghiệm thu task.
- **Preflight correction:** Independent review chấp thuận thiết kế kế hoạch; Owner cho phép sửa RAG filesystem isolation trong test settings/runner/fixtures, mapping vào M3-ENV, không task ID mới. Correction này không hoàn tất/accept M3-ENV; chưa triển khai product security policies, M3B hoặc Spotify Compliance Audit. Numeric limits D10 chưa được duyệt.

---

## 2. Chi Tiết Nghĩa Vụ M2 (`8` Canonical Tasks — `accepted` @ `13c8892d`)

| Task ID | Nguồn | Trạng thái hiện tại | Phụ thuộc |
| :--- | :--- | :--- | :--- |
| `M2-CHARTER` | `G2.1` | `accepted` (PR #33) | `M1-EXIT` accepted |
| `M2-ARCH` | `G2.2` (baseline) | `accepted` (PR #33) | `M2-CHARTER` |
| `M2-STANDARDS` | `G2.3` | `accepted` (PR #33) | `M2-CHARTER`, `M1-FORMAT` |
| `M2-RUNBOOK` | `G2.4` (foundation) | `accepted` (PR #33) | `M2-ARCH` |
| `M2-ROUTING` | `G3.1` | `accepted` (PR #33) | `M2-CHARTER`, `M2-STANDARDS` |
| `M2-WORKFLOWS` | `G3.2` (core) | `accepted` (PR #33) | `M2-ROUTING` |
| `M2-G2.5` | `G2.5`, `G-D01`, `M2-DEC-02/03` | `accepted` (PR #33) | `M2-STANDARDS`, `M2-RUNBOOK`, `M2-ROUTING`, `M1-TRACK` |
| `M2-EXIT` | `G2`/`G3` partial gates | `accepted` (PR #33) | `M2-ARCH`, `M2-WORKFLOWS`, `M2-G2.5` |

---

## 3. Chỉ Mục Canonical Tasks Đã Sanitize (`M0`–`M7`, `81` Tasks)

> Mô tả kỹ thuật chi tiết và tiêu chí từng task nằm tại nguồn điều phối `owner-local reference` (`Integrated Execution Plan`, `Stabilization Master Plan`, `Engineering Governance Master Plan`, lưu ngoài cây Git công khai). Bảng dưới đây liệt kê đầy đủ `81` canonical task IDs khớp `100%` với `Integrated Execution Plan`:

| Milestone | Danh sách đầy đủ Canonical Task IDs | Số tasks | Trạng thái | Cổng nghiệm thu (`Gate`) |
| :--- | :--- | :---: | :--- | :--- |
| **M0** | `M0-BASE`, `M0-RULES`, `M0-CONTEXT`, `M0-DECISIONS`, `M0-EXIT` | `5` | `accepted` (`5/5`) | `M0-EXIT` |
| **M1** | `M1-BASE`, `M1-NET`, `M1-THREAD`, `M1-RENAME`, `M1-COVERAGE`, `M1-VERIFY`, `M1-SEC`, `M1-FORMAT`, `M1-TRACK`, `M1-CI`, `M1-EXIT` | `11` | `accepted` (`11/11`) | `M1-EXIT` |
| **M2** | `M2-CHARTER`, `M2-ARCH`, `M2-STANDARDS`, `M2-RUNBOOK`, `M2-ROUTING`, `M2-WORKFLOWS`, `M2-G2.5`, `M2-EXIT` | `8` | `accepted` (`8/8`) | `M2-EXIT` |
| **M3** | **M3A (`9`):** `M3-ENV`, `M3-S1.1`, `M3-S1.2`, `M3-S1.3`, `M3-S1.4`, `M3-S1.5`, `M3-S1.6`, `M3-S1-SYNC`, `M3A-EXIT` · **M3B (`8`):** `M3-S2.1`, `M3-S2.2`, `M3-S2.3`, `M3-S2.4`, `M3-S2.5`, `M3-S2.6`, `M3-S2-SYNC`, `M3B-EXIT` | `17` | `planning` (`0/17`) | `M3A-EXIT`, `M3B-EXIT` |
| **M4** | `M4-S3.1`, `M4-S3.2`, `M4-S3.3`, `M4-S3.4`, `M4-S3.5`, `M4-S3.6`, `M4-STRICT`, `M4-FE-SYNC`, `M4-EXIT` | `9` | `pending` | `M4-EXIT` |
| **M5** | **M5A (`7`):** `M5-S4.1`, `M5-S4.2`, `M5-S4.3`, `M5-S4.4`, `M5-S4.5`, `M5-AI-SYNC`, `M5A-EXIT` · **M5B (`5`):** `M5-S5.1`, `M5-S5.2`, `M5-S5.3`, `M5-INTEGRATION-SYNC`, `M5B-EXIT` | `12` | `pending` | `M5A-EXIT`, `M5B-EXIT` |
| **M6** | **M6A (`5`):** `M6-S6.1`, `M6-S6.2`, `M6-S6.3`, `M6-EVAL`, `M6A-EXIT` · **M6B (`7`):** `M6-S7.1`, `M6-S7.2`, `M6-S7.3`, `M6-LEGACY`, `M6-S7.5`, `M6-RELEASE-SYNC`, `M6B-EXIT` | `12` | `pending` | `M6A-EXIT`, `M6B-EXIT` |
| **M7** | `M7-G3.4`, `M7-FORMAT`, `M7-HANDBOOK`, `M7-SKILLS`, `M7-ANTIDRIFT`, `M7-AGENT-QA`, `M7-CLOSE` | `7` | `pending` | `M7-CLOSE` |

---

## 4. Nghĩa Vụ Đồng Bộ Tài Liệu & Governance Chuyển Tiếp Sau M2

`M2` chỉ đóng **nền tảng tài liệu tối thiểu (Minimum Viable Governance)**. Các phần đồng bộ chuyên sâu được gắn chặt với milestone sản phẩm tương ứng:

- **Tại `M3` (`M3-S1-SYNC`, `M3-S2-SYNC`):** Đồng bộ kiến trúc auth/OAuth/thành phần bảo mật, data freshness, timezone cache, ADR quyết định `D01`–`D08`/`D10` và cập nhật `spotify-auth-users`, `spotify-tracker-pipeline`, `music-analytics-engine`, `system-security-audit`.
- **Tại `M4` (`M4-FE-SYNC`, `M4-STRICT`):** Đồng bộ hợp đồng hooks, strict TypeScript status, error/demo rules và `frontend-analytics-ui`.
- **Tại `M5` (`M5-AI-SYNC`, `M5-INTEGRATION-SYNC`):** Đồng bộ AI schema/circuit breaker/RAG boundaries, môi trường tích hợp thật, E2E runbooks và `music-ai-insights`.
- **Tại `M6` (`M6-RELEASE-SYNC`, `M6-LEGACY`):** Cập nhật deprecation/removal `/api/analytics/bar-chart-race/`, eval policy và checklist vận hành/rollback.
- **Tại `M7` (`M7-G3.4`, `M7-FORMAT`, `M7-HANDBOOK`, `M7-SKILLS`, `M7-ANTIDRIFT`, `M7-AGENT-QA`, `M7-CLOSE`):** Migrate `.agents/harness/` sang CLI, dọn sạch legacy format/Ruff debt + deferred AST/emoji verifier fixes, hoàn thiện handbook và nghiệm thu cuối chương trình.
