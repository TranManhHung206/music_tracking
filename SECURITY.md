# Security Policy — MusicTrack

## Chính Sách An Toàn & Báo Cáo Sự Cố

- **Trạng thái triển khai hiện tại:** Hệ thống đang ở giai đoạn phát triển/kiểm định cục bộ (`local/dev only`) và tiếp tục lộ trình hardening theo [docs/standards/SECURITY_AND_PRIVACY.md](docs/standards/SECURITY_AND_PRIVACY.md).
- **Không công khai lỗ hổng hoặc thông tin nhạy cảm:** Vui lòng **không** mở public GitHub Issue chứa thông tin bí mật, chuỗi token, dữ liệu nghe nhạc cá nhân hoặc hướng dẫn khai thác chi tiết chưa vá.
- **Cách báo cáo:** Liên hệ trực tiếp Project Owner qua kênh riêng tư của repository kèm mô tả phạm vi ảnh hưởng và phiên bản liên quan. Nếu phát hiện secret từng xuất hiện trong lịch sử Git, cần tiến hành thu hồi và xoay vòng khóa (`credential rotation`) ngay lập tức.

## Tiêu Chuẩn Bảo Mật Cốt Lõi

- Không lưu khóa bí mật (`SECRET_KEY`, `FERNET_SECRET_KEY`, `SPOTIFY_CLIENT_SECRET`, khóa AI provider) trong mã nguồn hoặc tài liệu; dùng mẫu tại [backend/.env.example](backend/.env.example).
- Toàn bộ token OAuth của người dùng được mã hóa xác thực bằng Fernet (AES-128-CBC + HMAC-SHA256, khóa 32 bytes) khi lưu DB và bị loại trừ khỏi payload API trả về client.
- Mọi kiểm tra bảo mật tĩnh được chạy tự động qua `scripts/verify.py` (không thay thế đánh giá phân quyền runtime và rà soát thủ công).
