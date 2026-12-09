# Workflow: Bugfix Triage (L2)

- **Trigger:** Sửa lỗi mã nguồn Backend, Frontend hoặc hạ tầng kiểm thử trong phạm vi đã xác định.
- **Tham chiếu chuẩn:** [../../docs/standards/DEVELOPMENT_WORKFLOW.md](../../docs/standards/DEVELOPMENT_WORKFLOW.md), [../../docs/standards/TESTING_AND_QA.md](../../docs/standards/TESTING_AND_QA.md).

## Điều Kiện Tiên Quyết (`Prerequisites`)
- Đọc L1 rule của miền bị ảnh hưởng (`backend_rules.md`, `frontend_rules.md` hoặc `security_ai_rules.md`).
- Nếu sửa lỗi đòi hỏi đổi API contract, schema DB hoặc quyết định `pending` (`D01`–`D11`), dừng chuyển sang `feature-and-contract-change.md` để xin Owner duyệt trước.

## Các Bước Thực Hiện
1. **Tái hiện lỗi (`Reproduce`):** Viết hoặc chạy test tái hiện lỗi trong môi trường cô lập (`config.settings_test` cho BE, Vitest/Node cho FE) trước khi sửa mã; xác nhận hành vi kỳ vọng từ yêu cầu/contract.
2. **Khoanh vùng nguyên nhân (`Root Cause`):** Đọc có chọn lọc chỉ các hàm/tệp liên quan; tra cứu [../../docs/runbooks/TROUBLESHOOTING_INDEX.md](../../docs/runbooks/TROUBLESHOOTING_INDEX.md) theo triệu chứng nếu cần.
3. **Vá tối thiểu (`Minimal Fix`):** Sửa gọn đúng nguyên nhân gốc; tuân thủ `G-D05` (docstring <= 80 từ tiếng Việt, không emoji); không làm yếu assertion hoặc xóa test để ép pass.
4. **Kiểm chứng (`Verify`):** Chạy targeted regression tests + `.\.venv\Scripts\python.exe scripts\verify.py --profile fast` (hoặc `deterministic` nếu sửa rộng/CI). Kiểm tra `ruff check` trên tệp đã sửa.

## Điều Kiện Dừng & Đầu Ra
- Dừng báo Owner nếu phát hiện lỗi chạm kiến trúc ngoài phạm vi hoặc vướng quyết định `pending`.
- Xuất báo cáo ngắn gồm root cause, files changed, bằng chứng verify (exit code `0`) và đủ 8 mục **Documentation Synchronization Gate**.
