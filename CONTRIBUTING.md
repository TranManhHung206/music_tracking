# Contributing to MusicTrack

Cảm ơn bạn đã đóng góp cho **MusicTrack**. Toàn bộ quy chuẩn kỹ thuật, quy trình phát triển và tiêu chuẩn kiểm định chính thức được lưu tại [docs/README.md](docs/README.md).

## Quy Trình Nhanh Cho Đóng Góp

1. Đọc [docs/standards/CODING_STANDARDS.md](docs/standards/CODING_STANDARDS.md), [docs/standards/GIT_AND_RELEASE.md](docs/standards/GIT_AND_RELEASE.md) và [docs/standards/DEVELOPMENT_WORKFLOW.md](docs/standards/DEVELOPMENT_WORKFLOW.md).
2. Không tạo Pull Request chứa secrets, tệp `.env`, cơ sở dữ liệu SQLite, tệp nhật ký cục bộ, đường dẫn tuyệt đối trên máy cá nhân hoặc emoji trong mã nguồn và tài liệu quản lý (`G-D05`).
3. Mọi thay đổi mã nguồn Python mới/sửa phải có docstring tiếng Việt có dấu đầy đủ, tối đa 80 từ, và không làm phát sinh lỗi mới trên cổng format/Ruff.
4. Chạy kiểm định ngoại tuyến bắt buộc trước khi gửi PR:

```bash
python scripts/verify.py --profile deterministic
```

Chỉ gửi Pull Request khi toàn bộ `required` checks trả trạng thái `passed` và đính kèm tóm tắt theo **Documentation Synchronization Gate** trong [docs/standards/DEVELOPMENT_WORKFLOW.md](docs/standards/DEVELOPMENT_WORKFLOW.md).
