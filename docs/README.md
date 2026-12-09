# MusicTrack Engineering Handbook

Tài liệu mục lục chính thức (`canonical documentation index`) cho dự án **MusicTrack**. Mọi tài liệu trong thư mục `docs/` đều đã được rà soát để phù hợp với repository công khai, tách biệt tri thức chuẩn khỏi kho lưu trữ cục bộ (`owner-local reference`, không thuộc cây Git công khai).

> **Nguyên tắc đọc có chọn lọc (`Progressive Context Loading`):** Không yêu cầu đọc toàn bộ mọi tài liệu dưới đây cho từng tác vụ. Tra theo cột **Khi nào cần đọc** và **Tầng**.

---

## Danh Mục Tài Liệu Canonical

| Doc ID | Đường dẫn | Loại | Tầng | Trạng thái | Khi nào cần đọc |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DOC-IDX` | `docs/README.md` | Index | L0/L1 | `active` | Định vị nguồn sự thật duy nhất theo chủ đề. |
| `GOV-CHT` | [governance/CHARTER.md](governance/CHARTER.md) | Governance | L2 | `active` | Hiểu mục tiêu sản phẩm, phạm vi và non-goals. |
| `GOV-PRI` | [governance/ENGINEERING_PRINCIPLES.md](governance/ENGINEERING_PRINCIPLES.md) | Governance | L2 | `active` | Áp dụng 10 nguyên tắc kỹ thuật khi thiết kế giải pháp. |
| `GOV-AUT` | [governance/DECISION_AUTHORITY.md](governance/DECISION_AUTHORITY.md) | Governance | L0/L1 | `active` | Xác định thứ bậc chỉ thị, quyền tự làm và ngưỡng cần phê duyệt. |
| `GOV-STA` | [governance/PROJECT_STATE.md](governance/PROJECT_STATE.md) | State | L0/L1 | `active` | Kiểm tra nhánh, milestone hiện hành, baseline kiểm định và blockers. |
| `GOV-DEC` | [governance/DECISION_REGISTER.md](governance/DECISION_REGISTER.md) | Decisions | L2/L3 | `active` | Tra cứu `G-D01`–`G-D07` đã duyệt và `D01`–`D11` đang chờ. |
| `GOV-BKL` | [governance/INTEGRATED_BACKLOG.md](governance/INTEGRATED_BACKLOG.md) | Backlog | L2/L3 | `active` | Xem lộ trình chuẩn `M0`–`M7` (`81` tasks) và nghĩa vụ chuyển tiếp. |
| `GOV-RTD` | [governance/RECONCILIATION_AND_TECH_DEBT.md](governance/RECONCILIATION_AND_TECH_DEBT.md) | Reconciliation | L3 | `active` | Kiểm tra đối soát source, `C-01`–`C-12`, deferred items và nợ dữ liệu CSV. |
| `STD-COD` | [standards/CODING_STANDARDS.md](standards/CODING_STANDARDS.md) | Standard | L1/L2 | `active` | Chuẩn `G-D05`, Backend Django, Frontend React/TS. |
| `STD-API` | [standards/API_AND_CONFIG_STANDARDS.md](standards/API_AND_CONFIG_STANDARDS.md) | Standard | L1/L2 | `active` | Thiết kế API, tương thích contract, phụ thuộc, `.env` và data assets. |
| `STD-QA` | [standards/TESTING_AND_QA.md](standards/TESTING_AND_QA.md) | Standard | L1/L2 | `active` | Tháp kiểm thử, offline default (`G-D07`), `scripts/verify.py`, coverage. |
| `STD-SEC` | [standards/SECURITY_AND_PRIVACY.md](standards/SECURITY_AND_PRIVACY.md) | Standard | L1/L2 | `active` | Zero-leakage, Fernet (AES-128-CBC + HMAC-SHA256), auth, RAG boundary và chính sách logging. |
| `STD-GIT` | [standards/GIT_AND_RELEASE.md](standards/GIT_AND_RELEASE.md) | Standard | L1/L2 | `active` | Quy tắc nhánh, Conventional Commits, PR review và an toàn Git. |
| `STD-WFL` | [standards/DEVELOPMENT_WORKFLOW.md](standards/DEVELOPMENT_WORKFLOW.md) | Workflow | L1/L2 | `active` | Chuẩn DoR, DoD, vòng đời tài liệu và Documentation Synchronization Gate. |
| `ARC-SYS` | [architecture/SYSTEM_OVERVIEW.md](architecture/SYSTEM_OVERVIEW.md) | Architecture | L3 | `active` | Kiến trúc `as-built` FE/BE/DB/Cache/Spotify/RAG/AI/CI và danh mục route. |
| `RUN-DEV` | [runbooks/LOCAL_DEVELOPMENT.md](runbooks/LOCAL_DEVELOPMENT.md) | Runbook | L3 | `active` | Cài đặt cục bộ, biến môi trường mẫu và lệnh kiểm định chuẩn. |
| `RUN-TRB` | [runbooks/TROUBLESHOOTING_INDEX.md](runbooks/TROUBLESHOOTING_INDEX.md) | Runbook | L3 | `active` | Chỉ mục xử lý sự cố thường gặp theo triệu chứng và nguồn xác minh. |
| `ADR-IDX` | [adr/README.md](adr/README.md) | ADR | L3 | `active` | Danh mục quyết định kiến trúc và ranh giới hồ sơ hồi cứu. |
| `ADR-TMP` | [adr/0000-template.md](adr/0000-template.md) | Template | L3 | `active` | Mẫu ghi nhận ADR mới. |
| `TPL-WRK` | [templates/WORK_TEMPLATES.md](templates/WORK_TEMPLATES.md) | Template | L2/L3 | `active` | Mẫu Task Plan, Review và Completion Report (gồm Doc-Sync Gate). |

---

## Tham Chiếu Ngoài Phạm Vi Public Git

- Kho lưu trữ gốc và báo cáo lịch sử thuộc Project Owner nằm tại kho cục bộ (`owner-local reference`, được loại trừ trong `.gitignore`). Các tài liệu trong `docs/` **không phụ thuộc** vào thư mục đó để thực hiện quy trình phát triển và kiểm định thông thường.
- Quy trình và chỉ dẫn dành riêng cho coding agent được đặt tại [../.agents/AGENTS.md](../.agents/AGENTS.md) và bảng trạng thái skill tại [../.agents/skills/README.md](../.agents/skills/README.md).
