# Workflow: Feature, Schema & API Contract Change (L2)

- **Trigger:** Yêu cầu thêm tính năng, thay đổi hành vi nghiệp vụ, UX/UI, API request/response/error shape, DB schema/migration, prompt/tool/RAG hoặc cấu hình CI/dependencies.
- **Tham chiếu chuẩn:** [../../docs/governance/DECISION_AUTHORITY.md](../../docs/governance/DECISION_AUTHORITY.md), [../../docs/standards/API_AND_CONFIG_STANDARDS.md](../../docs/standards/API_AND_CONFIG_STANDARDS.md).

## Điều Kiện Tiên Quyết (`Plan-First Gate`)
- **Bắt buộc trình kế hoạch trong chat để Project Owner phê duyệt trước khi sửa bất kỳ tệp mã nguồn nào.** Không tự tạo tệp `.md` kế hoạch ngoài phạm vi được duyệt.

## Các Bước Thực Hiện
1. **Kiểm tra DoR & Decisions:** Xác minh mục tiêu, `in-scope` / `out-of-scope`, các quyết định `G-D01`–`G-D07` và kiểm tra xem thay đổi có chạm `D01`–`D11` (`pending`) hay không.
2. **Đánh giá tác động (`Impact Analysis`):** Liệt kê mọi consumers FE/BE, TS interfaces (`frontend/src/types/`), cache keys (theo user + tham số period/timezone), migration SQL (`sqlmigrate`), và regression tests cần có.
3. **Chờ phê duyệt (`Approval Stop`):** Trình kế hoạch theo mẫu `TPL-WRK` trong [../../docs/templates/WORK_TEMPLATES.md](../../docs/templates/WORK_TEMPLATES.md) và dừng chờ Owner phản hồi.
4. **Triển khai & Kiểm định (`Implement & Verify`):** Thực hiện đúng phần đã duyệt, bổ sung tests (offline/mocked mặc định), chạy `.\.venv\Scripts\python.exe scripts\verify.py --profile deterministic`.
5. **Đồng bộ tri thức:** Chuyển sang [documentation-sync.md](documentation-sync.md).

## Điều Kiện Dừng
- Dừng ngay nếu phát sinh yêu cầu đổi API contract chưa lường trước hoặc phương án triển khai khác với kế hoạch đã duyệt.
