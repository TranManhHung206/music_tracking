# Project State — MusicTrack

- **Doc ID:** `GOV-STA`
- **Trạng thái:** `active` (nguồn sự thật duy nhất về trạng thái chương trình, thay thế `.agents/GOVERNANCE_STATE.md`)
- **Cập nhật sau bằng chứng gần nhất:** 2026-12-09

---

## 1. Snapshot Repository & Môi Trường

- **Chương trình:** System Stabilization & Engineering Governance (`Two Master Plans — One Integrated Backlog — One Execution Workflow`).
- **Revision `main` đã nghiệm thu gần nhất:** `13c8892d9968f2e17d2f34c3112a78a6ec624c7e` (PR #33 merged — M2; trước đó PR #23–#25 — M1).
- **Trạng thái triển khai chương trình:** Đã hoàn tất nghiệm thu M2 trên `main` (`@ 13c8892d`, PR #33); thực hiện đợt bảo trì bảo mật phụ thuộc có phạm vi giới hạn giữa `M2` và `M3` trước khi khởi động `M3`.
- **Mức phơi bày triển khai:** `local/dev only` (chưa mở public cho người dùng ngoài; không đánh đồng pass CI nền tảng với readiness cho production).

---

## 2. Trạng Thái Milestone (`M0`–`M7`)

| Milestone | Tên gọi | Trạng thái | Canonical Tasks hoàn tất | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| **M0** | Governance Emergency Cleanup | `accepted` | `5/5` | Nghiệm thu sau governance smoke tests (`M0-BASE`–`M0-EXIT`). |
| **M1** | Unified Engineering Foundation | `accepted` | `11/11` | PR #23, #24, #25 merged; PR CI `48010057166` & Main CI `48010715027` PASS; `F01`–`F05` accepted. |
| **M2** | Minimum Viable Engineering Governance | `accepted` | `8/8` | PR #33 merged (`13c8892d`); PR CI `48275881559` & Main CI `48276942130` PASS; smoke tests `10/10` PASS; `F01`–`F05` accepted; IDE compatibility issue closed (non-blocking). |
| **M3** | Security & Data Integrity | `pending` | `0/17` | M3A (`9`) + M3B (`8`); cần chốt `D01`–`D08`, `D10` trước các gate tương ứng. |
| **M4** | Frontend Reliability & Standards | `pending` | `0/9` | Gồm `M4-STRICT` sau `M4-S3.1`. |
| **M5** | AI Reliability & System Integration | `pending` | `0/12` | M5A (`7`) + M5B (`5`). |
| **M6** | Evaluation & Production Readiness | `pending` | `0/12` | M6A (`5`) + M6B (`7`, gồm `M6-LEGACY` theo `G-D04`). |
| **M7** | Governance Consolidation & Handoff | `pending` | `0/7` | Gồm `M7-G3.4`, `M7-FORMAT`, `M7-HANDBOOK`, `M7-SKILLS`, `M7-ANTIDRIFT`, `M7-AGENT-QA`, `M7-CLOSE`. |

- **Tổng tiến độ đã nghiệm thu:** **`24/81` canonical tasks** (`M0`: `5/5`, `M1`: `11/11`, `M2`: `8/8`; `M3`–`M7` đang `pending`).

---

## 3. Baseline Kiểm Định Được Duyệt Gần Nhất (M2 Acceptance Baseline)

> Các số liệu dưới đây phân tách rõ giữa hosted CI đã nghiệm thu và kết quả đo cục bộ Windows, **không** phải các ngưỡng bắt buộc được hardcode vĩnh viễn và **không** chứng minh sản phẩm đã an toàn để triển khai production.

- **Hosted CI đã nghiệm thu (Ubuntu runner sạch):** PR #33 CI run `48275881559` và post-merge `main` CI run `48276942130` đạt PASS. *(Lưu ý: JSON artifact chi tiết của hai hosted CI run trên chưa được tải trực tiếp trong workspace cục bộ, nên không mặc định số liệu coverage/timing của hosted CI trùng khớp hoàn toàn với kết quả chạy trên máy local Windows dưới đây.)*
- **Local Windows Deterministic Baseline (`run_id=b54ad74a-348` trên `78c3154` / `2acd70a` trước commit):**
  - **Deterministic gate (`scripts/verify.py --profile deterministic`):** `12/12` mandatory + `2/2` optional checks PASS (`exit=0`).
  - **Backend tests (`config.settings_test`):** `151` PASS; Backend coverage `74.34%` combined, `62.72%` branch (`92` tệp).
  - **Frontend Node tests (`npm test`):** `49` PASS.
  - **Frontend Vitest smoke tests:** `2` PASS; Vitest line coverage `2.79%` (trên toàn bộ `43` tệp `frontend/src/`).
  - **Verification tooling tests (`scripts/verification/test_verify.py`):** `17` PASS.
  - **Code & Format debt baseline:** `0` new format violations (`247` legacy debt); `0` new Ruff errors (`61` legacy Ruff findings).

---

## 4. Rủi Ro & Điểm Chặn Hiện Hành

- Các khiếm khuyết bảo mật/toàn vẹn dữ liệu ở lớp sản phẩm (OAuth atomic consume, phân quyền chi tiết `D01`/`D02`/`D04`, Celery post-commit sync, timezone-aware cache, multi-worker concurrency) nằm trong phạm vi `M3` chưa xử lý tại `M2`.
- Toàn bộ `D01`–`D10` và phần legacy RAG của `D11` vẫn đang `Pending decision` (chưa chặn `M2`, cần chốt trước `M3`–`M6`).
