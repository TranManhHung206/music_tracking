---
name: spotify-auth-users
description: "Quản lý luồng xác thực Spotify OAuth 2.0 (PKCE & Auth Code), mã hóa Token trong DB, tự động refresh Spotify token, và quản lý profile người dùng trong app backend/users."
---

# Spotify Auth & Users Skill

> **Trạng thái:** `stale` — Một số đặc tả/ví dụ cũ đã lệch mã nguồn hiện tại; bắt buộc kiểm tra source code thực tế (`backend/users/`, `backend/config/settings.py`, `backend/config/containment.py`) trước khi áp dụng. Sẽ đồng bộ đầy đủ tại `M3`.
> **Lưu ý thực tế:** Callback OAuth trả `exchange_code` dùng một lần và đổi qua `POST /api/users/spotify/exchange/`; biến khóa mã hóa là `FERNET_SECRET_KEY`; `REQUIRED_SCOPES` hiện chỉ còn `user-read-recently-played`; `get_spotify_session` dùng `User-Agent: MusicTrack/1.0`; `refresh_spotify_tokens` dùng UPDATE có điều kiện và bị chặn khi `SPOTIFY_CONTAINMENT_ENABLED` bật (mặc định). Callback không ghi đè `email`/`country` bằng `None` và không log/trả body phản hồi lỗi Spotify.

Kỹ năng này hướng dẫn quy trình phát triển tính năng Xác thực tài khoản Spotify OAuth 2.0, bảo mật lưu trữ Access/Refresh Token và quản lý thông tin người dùng trong ứng dụng `backend/users`.

---

## Workflow Chuẩn Hóa

1. **Khởi tạo và kiểm tra cấu hình Spotify App:** Đọc các biến môi trường `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI` từ `backend/.env` (`settings.py` mặc định `http://127.0.0.1:8000/api/users/spotify/callback/`). Đảm bảo Redirect URI khớp hoàn toàn giữa `.env` và Spotify Developer Dashboard.
2. **Thiết lập OAuth Flow & Scopes:** Cấu hình luồng Authorization Code Flow kèm State token chống CSRF (`oauth_flow_and_scopes.md`).
3. **Triển khai Mã hóa Token:** Áp dụng lớp mã hóa xác thực Fernet (AES-128-CBC + HMAC-SHA256) với khóa `FERNET_SECRET_KEY` trước khi lưu `access_token` và `refresh_token` vào database (`token_encryption_policy.md`).
4. **Xây dựng API Endpoints:** Triển khai các API trong `backend/users` (`spotify/login/`, `spotify/callback/`, `spotify/exchange/`, `spotify/disconnect/`, `me/`, `logout/`), loại trừ token bí mật khỏi serializer.
5. **Thiết lập Cơ chế Auto-Refresh Token:** Tự động kiểm tra `token_expires_at` và refresh token trước khi gọi Spotify API.
6. **Chạy kiểm tra nghiệm thu:** Ưu tiên chạy qua canonical CLI (`python scripts/verify.py --profile deterministic`) hoặc test cô lập của `users` (`python backend/manage.py test users --settings=config.settings_test`); script dưới đây thuộc skill `stale` nên **chỉ mang tính bổ trợ**, không phải mandatory product acceptance gate:
   ```powershell
   python .agents/skills/spotify-auth-users/scripts/verify_auth_config.py
   ```
   *Yêu cầu hoàn thành:* Kiểm thử runtime đạt pass và script trả exit code = 0 (không dựa vào chuỗi chữ đơn lẻ; script này không thay thế test concurrency/auth runtime ở `M3`).
