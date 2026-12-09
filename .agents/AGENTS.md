# MusicTrack Agent Governance Entry Point (L0)

> Tài liệu nạp mặc định (`always_on`) cho Coding Agent. Chi tiết đầy đủ nằm tại [../docs/README.md](../docs/README.md); chỉ đọc chọn lọc theo định tuyến L0–L3, không nạp toàn bộ kho lịch sử (`owner_md/` bị `.gitignore` và chỉ là `owner-local reference`).

## 1. Thứ Bậc Chỉ Thị & Quyền Hạn (`Instruction Precedence`)

1. An toàn nền tảng, sandbox và quyền công cụ của hệ thống.
2. Chỉ thị hiện hành của Project Owner và các quyết định đã phê duyệt ([DECISION_REGISTER.md](../docs/governance/DECISION_REGISTER.md): `G-D01`–`G-D07`, `M2-DEC-01`–`03`).
3. Chính sách bảo mật, quyền riêng tư và quy chuẩn kỹ thuật `active` trong `docs/`.
4. Kế hoạch công việc, tiêu chí nghiệm thu, ADR đã duyệt và quy tắc theo miền (`.agents/rules/` — chỉ bổ sung, không vượt quyền Tầng 3).
5. Workflows, skills và runbooks.

- **Plan-First & Authority Boundaries:** Với tính năng mới, thay đổi UX/UI, API contract, DB schema/migration, prompt/tool/RAG corpus hoặc phụ thuộc/CI: bắt buộc trình bày kế hoạch trong chat và dừng chờ Project Owner phê duyệt trước khi sửa mã. Không tự tạo file `.md` kế hoạch ngoài phạm vi được duyệt; không tự quyết định các mục `pending` (`D01`–`D11`); không tự `git commit`, `push`, `merge`, `reset`, `clean` hay `push --force`.
- **Preserve Owner Changes:** Tuyệt đối bảo toàn các thay đổi sẵn có của Project Owner (bao gồm tệp dữ liệu, `owner_md/`, `.vscode/` và khóa cục bộ); không xóa hoặc ghi đè dữ liệu cá nhân.

## 2. Quy Tắc Bất Biến (`Non-Negotiables`)

1. **Security & Privacy Boundaries (`STD-SEC`):** Không hardcode secrets (`SECRET_KEY`, `FERNET_SECRET_KEY`, `SPOTIFY_CLIENT_SECRET`, khóa LLM); không đọc/in giá trị `.env`; loại trừ token khỏi serializers và logs (`***REDACTED***`); mã hóa Spotify token bằng Fernet (AES-128-CBC + HMAC-SHA256); 100% truy vấn DB qua Django ORM tham số hóa; không dùng `dangerouslySetInnerHTML`; giữ nguyên ranh giới RAG Allowlist (`backend/**/*.py` + root `README.md`).
2. **No Silent Mock Fallback (`C-01`):** Trong phiên Live đã đăng nhập, tuyệt đối không tự rơi về `demoData` khi API trả 401/429/5xx hoặc mất mạng. Phải cô lập Error state theo khu vực kèm nút Thử lại; Demo Mode chỉ bật tường minh theo lựa chọn người dùng.
3. **Offline Verification Default (`G-D07`):** Kiểm thử deterministic mặc định phải chạy offline/mocked với `config.settings_test` và biên giả lập; không gọi Spotify/LLM trả phí trong deterministic gate.
4. **Evidence Before Completion (`STD-QA`):** Cấm báo hoàn thành khi chưa chạy kiểm định thực tế qua cổng duy nhất [../scripts/verify.py](../scripts/verify.py) sau chỉnh sửa cuối cùng. Phải dựa vào exit code `0`, artifact thực tế và phân biệt rõ `mandatory` vs `optional` checks (không tin chuỗi `"PASSED"` đơn lẻ). Mọi báo cáo kết thúc task phải đi kèm **Documentation Synchronization Gate** 8 mục.
5. **Format & Language (`G-D05`):** Hàm Python mới/sửa (`def`, `async def`, method, nested function) phải có docstring tiếng Việt có dấu đầy đủ **tối đa 80 từ**; comment mô tả logic dùng tiếng Việt có dấu; **tuyệt đối cấm emoji** trong code, comments, UI text, tài liệu quản lý và commit messages (không xóa emoji trong dữ liệu người dùng thực tế).

## 3. Định Tuyến Ngữ Cảnh & Fallback Tường Minh (`L0` -> `L1` -> `L2` -> `L3`)

> Cơ chế `trigger: model_decision` của L1 rules chỉ mang tính khuyến nghị (`advisory`), không phải cưỡng chế cứng. Nếu rule chưa tự nạp theo ngữ cảnh, agent bắt buộc tự đọc tệp tương ứng theo bảng dưới đây. Với tác vụ liên miền (`multi-domain tasks`), agent bắt buộc nạp đồng thời **tất cả** các L1 rules liên quan:

| Loại tác vụ | L1 Rule (đọc khi đụng miền) | L2 Workflow & Skills ưu tiên | L3 Canonical Docs (chọn lọc) |
| :--- | :--- | :--- | :--- |
| Sửa lỗi Backend / API / DB / Auth / Sync | [backend_rules.md](rules/backend_rules.md) | [bugfix-triage.md](workflows/bugfix-triage.md) + `spotify-auth-users` / `spotify-tracker-pipeline` / `music-analytics-engine` | [CODING_STANDARDS.md](../docs/standards/CODING_STANDARDS.md), [SYSTEM_OVERVIEW.md](../docs/architecture/SYSTEM_OVERVIEW.md) |
| Sửa UI / Hooks / Charts / Export | [frontend_rules.md](rules/frontend_rules.md) | [bugfix-triage.md](workflows/bugfix-triage.md) + `frontend-analytics-ui` | [CODING_STANDARDS.md](../docs/standards/CODING_STANDARDS.md) |
| Bảo mật / Phân quyền / AI / RAG / Prompt | [security_ai_rules.md](rules/security_ai_rules.md) | [security-incident-and-fix.md](workflows/security-incident-and-fix.md) + `system-security-audit` / `music-ai-insights` | [SECURITY_AND_PRIVACY.md](../docs/standards/SECURITY_AND_PRIVACY.md) |
| Tính năng mới / Đổi API contract | L1 theo miền bị ảnh hưởng | [feature-and-contract-change.md](workflows/feature-and-contract-change.md) | [API_AND_CONFIG_STANDARDS.md](../docs/standards/API_AND_CONFIG_STANDARDS.md), [DEVELOPMENT_WORKFLOW.md](../docs/standards/DEVELOPMENT_WORKFLOW.md) |
| Kiểm định / Review / Đồng bộ tài liệu | — | [verification-and-review.md](workflows/verification-and-review.md), [documentation-sync.md](workflows/documentation-sync.md) | [TESTING_AND_QA.md](../docs/standards/TESTING_AND_QA.md), [PROJECT_STATE.md](../docs/governance/PROJECT_STATE.md) |

- **Lưu ý trạng thái cũ (`stale` / `experimental`):** Kiểm tra trạng thái ở [skills/README.md](skills/README.md) trước khi dùng skill có nhãn `stale` (`M3`–`M5` mới đồng bộ đầy đủ). `.agents/harness/` là mã `experimental / unwired` chờ migrate tại `M7-G3.4`, tách biệt hoàn toàn với runtime `backend/ai_engine/services/facts_agent/harness.py`.
