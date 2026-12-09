---
trigger: model_decision
description: "Quy tắc miền Backend (Django 5, DRF, ORM, Celery, Redis Caching, Test Isolation) — chỉ nạp khi làm việc trong backend/ hoặc scripts/."
---

# Backend Domain Rules (L1 — Advisory Scoped)

> **Cơ chế nạp:** `trigger: model_decision` (khuyến nghị, không thay thế định tuyến tường minh ở `AGENTS.md`). Bổ sung cho các chuẩn mực trong [../../docs/standards/CODING_STANDARDS.md](../../docs/standards/CODING_STANDARDS.md) và [../../docs/standards/API_AND_CONFIG_STANDARDS.md](../../docs/standards/API_AND_CONFIG_STANDARDS.md); không ghi đè quy tắc bảo mật toàn cục.

1. **Tách lớp bắt buộc (`Layered Architecture`):**
   - `models.py`: Schema, compound indexes và DB constraints (`UniqueConstraint(fields=['user', 'played_at'])` trên `ListeningHistory`).
   - `serializers.py`: Validate input và loại trừ trường token nhạy cảm ở output.
   - `services/` & `services.py`: Chứa nghiệp vụ thuần túy; không viết truy vấn nặng hay gọi external API trực tiếp trong `views.py`.
   - `tasks.py`: Celery tasks phải có bounded retries và xử lý HTTP 429 (`Retry-After`).
2. **Hiệu năng & Tính đúng đắn DB:**
   - Tránh N+1 queries bằng `select_related()` và `prefetch_related()`.
   - Thống kê dùng hàm tổng hợp cấp DB (`Avg`, `Count`, `ExtractHour`, `ExtractIsoWeekDay`) và `versioned cache` (`analytics_ver:{user_id}` trong `analytics/services/caching.py`). Không giả định triển khai thay đổi trước khi chốt `D03`/`D06`/`D07`/`D08` tại `M3`.
3. **Migration & Schema Safety:**
   - Luôn chạy `makemigrations --check --dry-run` với tên app cụ thể và kiểm tra `sqlmigrate`; không sửa migration đã áp dụng khi chưa được Owner phê duyệt.
4. **Kiểm định Backend Offline (`G-D07`):**
   - Chạy kiểm thử đơn vị với `--settings=config.settings_test` (`IsolatedDiscoverRunner`: chặn mạng và đồng bộ thread nền).
   - Trước khi hoàn thành, chạy `.\.venv\Scripts\python.exe scripts\verify.py --profile deterministic` (hoặc `--profile fast` khi chỉnh nhẹ) và `ruff check` trên các tệp đã sửa.
