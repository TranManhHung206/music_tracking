# Project State — MusicTrack

- **Doc ID:** `GOV-STA`
- **Trạng thái:** `active` (nguồn sự thật duy nhất về trạng thái chương trình, thay thế `.agents/GOVERNANCE_STATE.md`)
- **Cập nhật sau bằng chứng gần nhất:** 2026-12-09

---

## 1. Snapshot Repository & Môi Trường

- **Chương trình:** System Stabilization & Engineering Governance (`Two Master Plans — One Integrated Backlog — One Execution Workflow`).
- **Revision `main` đã nghiệm thu gần nhất:** `2acd70ad12b9bb2011528d1c8556630823627063` (PR #23, PR #24, PR #25 merged).
- **Nhánh làm việc hiện tại:** `governance/m2-foundation` (tạo từ `main` @ `2acd70ad12b9bb2011528d1c8556630823627063`).
- **Mức phơi bày triển khai:** `local/dev only` (chưa mở public cho người dùng ngoài; không đánh đồng pass CI nền tảng với readiness cho production).

---

## 2. Trạng Thái Milestone (`M0`–`M7`)

| Milestone | Tên gọi | Trạng thái | Canonical Tasks hoàn tất | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| **M0** | Governance Emergency Cleanup | `accepted` | `5/5` | Nghiệm thu sau governance smoke tests (`M0-BASE`–`M0-EXIT`). |
| **M1** | Unified Engineering Foundation | `accepted` | `11/11` | PR #23, #24, #25 merged; PR CI `48010057166` & Main CI `48010715027` PASS; `F01`–`F05` accepted. |
| **M2** | Minimum Viable Engineering Governance | `under_review` | `8/8` triển khai; `0/8` nghiệm thu | Hoàn tất triển khai `M2-A`–`M2-D` (`M2-CHARTER`–`M2-EXIT`); đang chờ Project Owner chạy 10 smoke tests độc lập và post-merge hosted CI trước khi chốt `accepted`. |
| **M3** | Security & Data Integrity | `pending` | `0/17` | M3A (`9`) + M3B (`8`); cần chốt `D01`–`D08`, `D10` trước các gate tương ứng. |
| **M4** | Frontend Reliability & Standards | `pending` | `0/9` | Gồm `M4-STRICT` sau `M4-S3.1`. |
| **M5** | AI Reliability & System Integration | `pending` | `0/12` | M5A (`7`) + M5B (`5`). |
| **M6** | Evaluation & Production Readiness | `pending` | `0/12` | M6A (`5`) + M6B (`7`, gồm `M6-LEGACY` theo `G-D04`). |
| **M7** | Governance Consolidation & Handoff | `pending` | `0/7` | Gồm `M7-G3.4`, `M7-FORMAT`, `M7-HANDBOOK`, `M7-SKILLS`, `M7-ANTIDRIFT`, `M7-AGENT-QA`, `M7-CLOSE`. |

- **Tổng tiến độ đã nghiệm thu:** **`16/81` canonical tasks** (`M0`: `5/5`, `M1`: `11/11`; `M2` đang `under_review` với `8/8` triển khai và `0/8` nghiệm thu).

---

## 3. Baseline Kiểm Định Được Duyệt Gần Nhất (M1 Acceptance Baseline)

> Các số liệu dưới đây phản ánh kết quả đo tại lần kiểm chứng được duyệt cho M1, **không** phải các ngưỡng bắt buộc được hardcode vĩnh viễn và **không** chứng minh sản phẩm đã an toàn để triển khai production.

- **Backend tests (`config.settings_test`):** `149` PASS.
- **Frontend Node tests (`npm test`):** `49` PASS.
- **Frontend Vitest smoke tests:** `2` PASS; Vitest line coverage `2.79%` (trên toàn bộ `43` tệp `frontend/src/`).
- **Verification tooling tests (`scripts/verification/test_verify.py`):** `16` PASS.
- **Hosted deterministic quality gate (`scripts/verify.py --profile deterministic`):** `12/12` mandatory checks PASS.
- **Backend coverage:** `74.08%` combined, `62.28%` branch.
- **Code & Format debt baseline:** `0` new format violations; `247` legacy format violations; `61` legacy Ruff findings.

---

## 4. Rủi Ro & Điểm Chặn Hiện Hành

- Các khiếm khuyết bảo mật/toàn vẹn dữ liệu ở lớp sản phẩm (OAuth atomic consume, phân quyền chi tiết `D01`/`D02`/`D04`, Celery post-commit sync, timezone-aware cache, multi-worker concurrency) nằm trong phạm vi `M3` chưa xử lý tại `M2`.
- Toàn bộ `D01`–`D10` và phần legacy RAG của `D11` vẫn đang `Pending decision` (chưa chặn `M2`, cần chốt trước `M3`–`M6`).
