# Workflow: Security Incident & Fix (L2)

- **Trigger:** Phát hiện lỗ hổng phân quyền, lộ bí mật/token, SQLi/XSS, rò rỉ dữ liệu cross-user, indirect prompt injection hoặc mở rộng ngoài ý muốn trong RAG ingestion.
- **Tham chiếu chuẩn:** [../rules/security_ai_rules.md](../rules/security_ai_rules.md), [../../docs/standards/SECURITY_AND_PRIVACY.md](../../docs/standards/SECURITY_AND_PRIVACY.md).

## Nguyên Tắc Khẩn Cấp (`Containment First`)
- Nếu rủi ro phơi bày trên repository công khai là nghiêm trọng, báo Project Owner ngay lập tức; không chờ hết giai đoạn mới báo cáo.
- **Tuyệt đối không** in chuỗi bí mật thật, token thật, `.env` hoặc hướng dẫn khai thác chi tiết lên log, commit, PR hay tài liệu công khai. Không tự ý xoay vòng khóa (`rotation`) hoặc viết lại lịch sử Git (`rebase`/`force-push`) khi chưa có lệnh từ Owner.

## Các Bước Thực Hiện
1. **Khoanh vùng & Xác nhận bằng test âm tính:** Tạo test tái hiện bằng dữ liệu giả lập (`synthetic fixtures`) chứng minh lỗ hổng bị từ chối hoặc chặn trước khi vá.
2. **Vá phòng vệ theo tầng (`Defense-in-Depth`):** Sửa tại boundary xác thực, permission, serializer sanitization, ORM query hoặc RAG allowlist; bảo toàn các test và dữ liệu người dùng hiện có.
3. **Kiểm toán & Che giấu (`Audit & Redact`):** Chạy `.\.venv\Scripts\python.exe scripts\verification\security_check.py --json`, `scripts/verify.py --profile deterministic`, và kiểm tra log chẩn đoán không chứa bí mật thô.
4. **Đề xuất xử lý tiếp theo:** Nếu liên quan secret từng xuất hiện trên Git history, trình phương án để Owner thực hiện credential rotation.
5. **Đồng bộ tài liệu an toàn:** Ghi nhận bản vá và test tại `docs/` mà không công khai chi tiết khai thác nhạy cảm.
