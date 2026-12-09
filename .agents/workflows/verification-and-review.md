# Workflow: Verification, Quality Gate & Review (L2)

- **Trigger:** Kiểm tra chất lượng trước khi báo cáo hoàn thành task/milestone hoặc chuẩn bị changeset review/PR.
- **Tham chiếu chuẩn:** [../../docs/standards/TESTING_AND_QA.md](../../docs/standards/TESTING_AND_QA.md), [../../docs/standards/GIT_AND_RELEASE.md](../../docs/standards/GIT_AND_RELEASE.md).

## Các Bước Thực Hiện
1. **Chạy cổng kiểm định duy nhất (`scripts/verify.py`):**
   - Sửa nhẹ: `.\.venv\Scripts\python.exe scripts\verify.py --profile fast`
   - Đầy đủ (bắt buộc trước PR/milestone): `.\.venv\Scripts\python.exe scripts\verify.py --profile deterministic --output artifacts\verify\local-deterministic.json`
2. **Kiểm tra tách bạch kết quả (`No False-Green`):**
   - Mọi `required` check phải đạt `exit_code == 0` và `status == "passed"`.
   - Ghi rõ trạng thái từng `optional` check (`ruff-baseline`, `agent-harness-tests`); không báo "tất cả passed" nếu có check chưa chạy hoặc lỗi.
   - Không chạy live AI eval hoặc chạm ONNX cache cá nhân của Owner trong profile deterministic.
3. **Kiểm tra Lint, Format & Git Hygiene:**
   - `.\.venv\Scripts\python.exe scripts\verification\format_check.py --mode transition` -> `new_violations=0` (cấm sửa `format_baseline.json` để che lỗi mới).
   - `.\.venv\Scripts\python.exe -m ruff check <cac_file_da_sua>` -> `0` lỗi mới.
   - Kiểm tra `git status --short`, `git diff --check`, `git check-ignore`, bảo đảm không staged `.env`, DB, `owner_md/`, `.vscode/`, `artifacts/` hay thay đổi của Owner.
4. **Trình bày báo cáo & Chờ review:** Chỉ đề xuất commit plan/lệnh Git nếu có yêu cầu; không tự `git commit`, `push`, hay `merge`.
