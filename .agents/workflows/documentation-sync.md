# Workflow: Documentation & Skill Synchronization (L2)

- **Trigger:** Bước cuối bắt buộc sau mọi thay đổi mã nguồn, cấu hình, API hoặc quy trình trước khi bàn giao.
- **Tham chiếu chuẩn:** [../../docs/standards/DEVELOPMENT_WORKFLOW.md](../../docs/standards/DEVELOPMENT_WORKFLOW.md), [../../docs/README.md](../../docs/README.md).

## Các Bước Thực Hiện
1. **Đánh giá 8 hạng mục của Documentation Synchronization Gate:**
   - Implementation, Architecture, API contract, Security & privacy, Testing, Rules & skills, Documentation, và Decisions required.
2. **Cập nhật đúng nguồn canonical (`Single Source of Truth`):**
   - Nếu có thay đổi kiến trúc/route/state/standards/runbook: cập nhật tệp tương ứng trong `docs/` bằng đường dẫn tương đối, phân tách `as-built` vs `target`.
   - Nếu thay đổi không làm sai lệch tri thức đã tài liệu hóa: ghi `Documentation impact: None` kèm lý do (không sửa Markdown một cách hình thức).
3. **Đồng bộ `.agents/skills/` có kỷ luật:**
   - Nếu một phần code thuộc skill có nhãn `stale` vừa được ổn định và kiểm chứng ở milestone tương ứng (`M3`–`M6`): cập nhật ví dụ/references/status của skill đó bằng đường dẫn tương đối sạch. Không viết lại skill cho phần chưa được ổn định.
4. **Kiểm định tài liệu sau chỉnh sửa:**
   - Chạy `.\.venv\Scripts\python.exe scripts\verification\format_check.py --mode transition` (`0` emoji, `0` vi phạm mới) và `security_check.py` (không lộ secret/absolute local path).
   - Không mở rộng phạm vi RAG corpus vào `docs/`, `.agents/` hoặc `owner_md/`.
