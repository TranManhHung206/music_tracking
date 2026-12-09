# Token Encryption Policy

## 1. Nguyên Tắc Cốt Lõi
Access Token và Refresh Token của Spotify cấp quyền truy cập vào dữ liệu cá nhân của người dùng. Theo tiêu chuẩn NFR-2 (Bảo mật & Quyền riêng tư), các token này **tuyệt đối không được lưu dưới dạng văn bản thuần (plaintext)** trong Database.

## 2. Giải Pháp Mã Hóa Được Phê Duyệt
* **Chuẩn mã hóa:** Mã hóa xác thực Fernet (AES-128-CBC + HMAC-SHA256, khóa 32 bytes gồm 16 bytes ký và 16 bytes mã hóa) qua thư viện `cryptography`.
* **Encryption Key (`FERNET_SECRET_KEY`):**
  - Khóa bí mật 32-byte (Base64-encoded), đọc từ biến môi trường `FERNET_SECRET_KEY` tại `backend/config/settings.py`.
  - Được lưu trong biến môi trường `backend/.env` hoặc Secret Manager.
  - Không bao giờ commit khóa lên git.

## 3. Triển khai trong Django Services (`backend/users/services/encryption.py`)
Sử dụng Service Helper giải mã/mã hóa với `settings.FERNET_SECRET_KEY`:
```python
from cryptography.fernet import Fernet
from django.conf import settings

def get_cipher():
    return Fernet(settings.FERNET_SECRET_KEY)

def encrypt_token(plain_token: str) -> str:
    if not plain_token:
        return ""
    cipher = get_cipher()
    return cipher.encrypt(plain_token.encode('utf-8')).decode('utf-8')

def decrypt_token(encrypted_token: str) -> str:
    if not encrypted_token:
        return ""
    cipher = get_cipher()
    return cipher.decrypt(encrypted_token.encode('utf-8')).decode('utf-8')
```

## 4. Quy tắc Truy xuất & Cập nhật
- Chỉ giải mã token trong memory ngay trước khi gửi request tới Spotify Web API.
- Khi cập nhật Refresh Token, tiến hành mã hóa lại ngay lập tức.
- Xóa sạch token khi người dùng bấm "Disconnect Spotify" hoặc hủy tài khoản.
