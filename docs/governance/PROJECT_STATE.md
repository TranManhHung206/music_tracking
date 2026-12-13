# Project State — MusicTrack

- **Doc ID:** `GOV-STA`
- **Trạng thái:** `active` (nguồn sự thật duy nhất về trạng thái chương trình, thay thế `.agents/GOVERNANCE_STATE.md`)
- **Cập nhật sau bằng chứng gần nhất:** 2026-12-13

---

## 1. Snapshot Repository & Môi Trường

- **Chương trình:** System Stabilization & Engineering Governance (`Two Master Plans — One Integrated Backlog — One Execution Workflow`).
- **Revision repository đã được Owner chấp nhận gần nhất:** `79e79e45b67804fb252f518d3d175e95cc74128d` (PR #35 merged — Dependency Security Maintenance). **M2 acceptance baseline** vẫn là `13c8892d9968f2e17d2f34c3112a78a6ec624c7e` (PR #33).
- **Trạng thái triển khai chương trình:** Remediation PR #35 đã merge, được Owner chấp nhận và post-merge integration verified; ongoing dependency findings/alert reconciliation được theo dõi riêng (mục 3.1), không đặt điều kiện zero vulnerabilities vĩnh viễn để mở toàn bộ M3. `M3` đang `planning`; independent review chấp thuận thiết kế kế hoạch, Owner cho phép preflight test isolation correction thuộc nghĩa vụ M3-ENV, chưa phê duyệt product policies `M3A` hoặc `M3B`.
- **Mức phơi bày triển khai:** `local/dev only` (chưa mở public cho người dùng ngoài; không đánh đồng pass CI nền tảng với readiness cho production).

---

## 2. Trạng Thái Milestone (`M0`–`M7`)

| Milestone | Tên gọi | Trạng thái | Canonical Tasks hoàn tất | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| **M0** | Governance Emergency Cleanup | `accepted` | `5/5` | Nghiệm thu sau governance smoke tests (`M0-BASE`–`M0-EXIT`). |
| **M1** | Unified Engineering Foundation | `accepted` | `11/11` | PR #23, #24, #25 merged; PR CI `48010057166` & Main CI `48010715027` PASS; `F01`–`F05` accepted. |
| **M2** | Minimum Viable Engineering Governance | `accepted` | `8/8` | PR #33 merged (`13c8892d`); PR CI `48275881559` & Main CI `48276942130` PASS; smoke tests `10/10` PASS; `F01`–`F05` accepted; IDE compatibility issue closed (non-blocking). |
| **M3** | Security & Data Integrity | `planning` | `0/17` | M3A (`9`) + M3B (`8`); kế hoạch M3A chờ Owner/independent review, quyết định trước từng gate; chưa triển khai. |
| **M4** | Frontend Reliability & Standards | `pending` | `0/9` | Gồm `M4-STRICT` sau `M4-S3.1`. |
| **M5** | AI Reliability & System Integration | `pending` | `0/12` | M5A (`7`) + M5B (`5`). |
| **M6** | Evaluation & Production Readiness | `pending` | `0/12` | M6A (`5`) + M6B (`7`, gồm `M6-LEGACY` theo `G-D04`). |
| **M7** | Governance Consolidation & Handoff | `pending` | `0/7` | Gồm `M7-G3.4`, `M7-FORMAT`, `M7-HANDBOOK`, `M7-SKILLS`, `M7-ANTIDRIFT`, `M7-AGENT-QA`, `M7-CLOSE`. |

- **Tổng tiến độ đã nghiệm thu:** **`24/81` canonical tasks** (`M0`: `5/5`, `M1`: `11/11`, `M2`: `8/8`; `M3` đang `planning`, `M4`–`M7` `pending`). Dependency Security Maintenance không tạo milestone/task mới.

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

### 3.1. Dependency Maintenance & Reconciliation Sau PR #35

- **Acceptance record:** [PR #35](https://github.com/TranManhHung206/music_tracking/pull/35), head `d56b0bd8afbd7633b0bea12ee9182c6948b8a33b`, merge `79e79e45b67804fb252f518d3d175e95cc74128d`; merge tree khớp head PR. Local `main` đã fast-forward tới merge revision ngày `2026-12-13`, không có thay đổi Owner trước reconciliation.
- **Hosted evidence đã kiểm tra qua GitHub:** [PR CI 48591305813](https://github.com/TranManhHung206/music_tracking/actions/runs/48591305813) và [main deterministic CI 48594717056](https://github.com/TranManhHung206/music_tracking/actions/runs/48594717056) `completed/success`; [48594727440](https://github.com/TranManhHung206/music_tracking/actions/runs/48594727440) là job Dependabot `update-pip-graph` thành công, không phải một deterministic run thứ hai. Chưa tải hosted artifacts nên không gán coverage/timing local cho hosted CI.
- **Evidence remediation lịch sử (Owner/PR report):** npm audit `16 → 0`, production `4 → 0`; pip-audit `62 → 5` entries / `4` CVEs ChromaDB; Fernet `49.0.0 → 50.0.2` compatibility PASS; clean Python `151/151` tests; local `run_id=c6b3192d-4d3`, `12/12` mandatory + `2/2` optional PASS. Đây không phải kết quả audit mới.
- **Audit mới ngày 2026-12-13:** lockfile npm audit và `--omit=dev` đều `0` findings (`exit=0`). Snapshot package đã cài có `21` advisory entries trên `3` packages: ChromaDB `5` entries / `4` CVEs đã duyệt; orjson `4` CVEs mới cần triage; pip local `12` entries / `6` CVEs sau gộp alias/trùng lặp. Không so trực tiếp audit toàn bộ local environment với clean environment lịch sử. Xem [risk reconciliation](RECONCILIATION_AND_TECH_DEBT.md#6-reconciliation-sau-merge-ngay-2026-12-13).
- **Local environment:** `pip check` sạch; các direct requirements và security constraints đáp ứng manifest, `cryptography==50.0.2`, `chromadb==1.5.9`; các package có trong cả lockfile và metadata `node_modules` khớp phiên bản. Không cài lại/nâng gói trong `.venv` của Owner.
- **Local verification sau reconciliation docs:** `run_id=0cfa4533-c36` và `ca1a7c15-550`, revision `79e79e4`, `dirty=True` (chỉ documentation diff); deterministic `exit=0`, `12/12` mandatory + `2/2` optional PASS, Backend `151`, Node `49`, Vitest `2`, tooling `17`; format `0` vi phạm mới, Ruff `61` legacy findings. Run thứ hai bật `PYTHON_DOTENV_DISABLED=1`. Đây là local regression evidence, không phải hosted metrics hay nghiệm thu runtime security M3A. Artifacts local: `artifacts/verify/m3-planning-deterministic.json`, `artifacts/verify/m3-planning-final.json`; giới hạn RAG isolation được ghi ở risk reconciliation.
- **Closure reconciliation:** `PR #35 remediation accepted / post-merge integration verified / ongoing findings awaiting disposition / alerts unreconciled`; không tự mở rộng RR-DEP-01 cho orjson hoặc pip. `github-security` MCP vẫn không có trong session, không có API Dependabot alerts được expose. Không suy ra alerts đã đóng từ CI/audit hoặc khẳng định synchronization delay khi chưa có alert evidence. New findings không đảo ngược acceptance PR #35 hoặc M0–M2.
- **Preflight được duyệt:** Chỉ sửa test settings/runner/fixtures để chặn dotenv và persistent RAG paths ngoài vùng test trước constructor, giữ production RAG code nguyên trạng. M3-ENV vẫn chưa accepted: target-store feasibility, D03 và real concurrency còn pending; M3 vẫn `0/17`, tổng `24/81`. Kiểm định trên source-isolated snapshot trước; không đọc nội dung Owner DB/ChromaDB hoặc gọi Spotify/LLM thật. Spotify Compliance Review/Audit là workstream riêng chưa thực hiện.

## 4. Rủi Ro & Điểm Chặn Hiện Hành

- Các khiếm khuyết bảo mật/toàn vẹn dữ liệu ở lớp sản phẩm (OAuth atomic consume, phân quyền chi tiết `D01`/`D02`/`D04`, Celery post-commit sync, timezone-aware cache, multi-worker concurrency) nằm trong phạm vi `M3` chưa xử lý tại `M2`.
- Toàn bộ `D01`–`D10` và phần legacy RAG của `D11` vẫn đang `Pending decision` (chưa chặn `M2`, cần chốt trước `M3`–`M6`).
- RR-DEP-01 giữ `open — temporarily accepted residual risk`; finding orjson riêng chưa được accept. Static embedded call graph và benign probe chưa thấy Python orjson calls, không phải chứng minh mọi nhánh không reachable; cần disposition trước mở rộng RAG exposure/public deployment, không chặn planning hoặc isolated security fixes chỉ vì chưa đạt zero advisories. Pip 26.3.1 đã được kiểm chứng trong environment riêng, pip Owner chưa thay. M3A product decisions `D01`, `D02`/phần RAG `D11`, `D03`, `D04`, `D10` vẫn pending; real target concurrency chưa verified.
