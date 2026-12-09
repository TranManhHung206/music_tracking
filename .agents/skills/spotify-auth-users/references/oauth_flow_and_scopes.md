# Spotify OAuth 2.0 Flow & Scopes Specification

> **Trạng thái:** `stale (cập nhật một phần tại M0)` — Kiểm tra `backend/users/views.py` và `backend/config/settings.py` trước khi sửa đổi; hoàn thiện atomic consume ở `M3-S1.3`.

## 1. Luồng Xác thực (Authorization Code Flow + One-Time Exchange Code)

1. **Khởi tạo Đăng nhập:**
   - Client gọi `GET /api/users/spotify/login/`
   - Server sinh chuỗi ngẫu nhiên `state` lưu tạm vào cache/session để chống CSRF.
   - Redirect người dùng đến `https://accounts.spotify.com/authorize` với query params:
     - `client_id`: ID ứng dụng
     - `response_type`: `code`
     - `redirect_uri`: Lấy từ `SPOTIFY_REDIRECT_URI` trong `backend/.env` (`settings.py` mặc định `http://127.0.0.1:8000/api/users/spotify/callback/`, phải khớp tuyệt đối với Spotify Developer Dashboard — lưu ý `C-07`)
     - `scope`: Chuỗi các quyền cách nhau bởi dấu cách
     - `state`: Chuỗi token chống CSRF
     - `show_dialog`: `true` (nếu muốn người dùng chọn tài khoản)

2. **Tiếp nhận Callback & Bàn giao `exchange_code` (`C-06`):**
   - Spotify điều hướng về `GET /api/users/spotify/callback/?code=...&state=...`
   - Kiểm tra `state` hợp lệ.
   - Gửi POST request tới `https://accounts.spotify.com/api/token` để đổi `code` lấy `access_token` và `refresh_token`.
   - Sau khi lưu profile/token vào DB, backend sinh mã trao đổi một lần `exchange_code` (TTL 60s) và redirect về Frontend: `<FRONTEND_URL>/?exchange_code=<exchange_code>&auth_success=true` (không truyền auth token trực tiếp trên URL).
   - Frontend gửi `POST /api/users/spotify/exchange/` kèm `exchange_code` để nhận DRF Auth Token và thông tin user.

3. **Lấy thông tin Người dùng:**
   - Gửi GET request tới `https://api.spotify.com/v1/me` với `Authorization: Bearer <access_token>`.
   - Lấy `id`, `display_name`, `email`, `images`.

---

## 2. Danh sách Scopes Bắt buộc (Least Privilege Principle)

| Scope | Mục đích sử dụng | Bắt buộc |
| :--- | :--- | :--- |
| `user-read-recently-played` | Cào lịch sử nghe nhạc gần đây (Auto-Scrobble) | Có |
| `user-top-read` | Lấy dữ liệu Top Tracks / Top Artists | Có |
| `user-read-private` | Lấy thông tin tài khoản (quốc gia, loại tài khoản) | Có |
| `user-read-email` | Lấy email liên kết để tạo tài khoản User | Có |
| `user-read-playback-state` | Kiểm tra trạng thái đang phát nhạc (Tùy chọn) | Không |

---

## 3. Quy tắc Bảo mật
- Tuyệt đối không lưu Client Secret ở Frontend.
- Mã hóa toàn bộ Access Token và Refresh Token bằng `FERNET_SECRET_KEY` trước khi ghi vào Database.
- `[stale — chưa triển khai trên DRF Token hiện tại; theo dõi vòng đời session/token tại M3-S1.4 / D04]` Session timeout sau 7 ngày không hoạt động.
