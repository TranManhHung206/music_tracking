# Troubleshooting Index (Chỉ Mục Sự Cố Thường Gặp)

- **Doc ID:** `RUN-TRB`
- **Trạng thái:** `active`
- **Ghi chú nguồn:** Chỉ mục chắt lọc theo triệu chứng từ kinh nghiệm vận hành; bản ghi chi tiết lịch sử thuộc `owner-local reference` (không bắt buộc đọc trong quy trình thường nhật).

---

| Lĩnh vực | Triệu chứng thường gặp | Nguyên nhân & Cách xử lý chuẩn | Kiểm chứng liên quan |
| :--- | :--- | :--- | :--- |
| **OAuth & Auth** | Spotify trả `INVALID_CLIENT: Invalid redirect URI` hoặc kẹt phiên localhost/127.0.0.1 | `SPOTIFY_REDIRECT_URI` trong `backend/.env` lệch host/port so với Spotify Dashboard. Thống nhất `http://127.0.0.1:8000/api/users/spotify/callback/`. | `backend/users/tests.py` |
| **OAuth & Auth** | Không tìm thấy token trên URL `?token=` như tài liệu cũ | Luồng hiện tại trả `exchange_code` dùng một lần và đổi qua `POST /api/users/spotify/exchange/`. Không đọc token qua query param. | `backend/users/views.py` |
| **Analytics & Cache** | Đổi múi giờ hoặc vừa đồng bộ xong nhưng biểu đồ chưa đổi | `analytics/services/caching.py` dùng versioned cache (`analytics_ver:{user_id}`); cần tăng version key sau khi sync dữ liệu mới (`M3-S2.4` sẽ chuẩn hóa toàn bộ freshness). | `backend/analytics/tests.py` |
| **Frontend UI** | Xuất ảnh `ShareableCard` lỗi với màu `oklch(...)` của Tailwind v4 | Chỉ dùng `html2canvas-pro` (không dùng `html2canvas`/`html-to-image` cũ). | `frontend/package.json`, `npm run build` |
| **Frontend Live/Demo** | API lỗi trả 401/500 khiến UI dễ bị hiểu nhầm chuyển sang mock | Phiên Live **không được** fallback sang `demoData.ts`; hiển thị Error state cô lập theo section kèm Retry. | `docs/standards/CODING_STANDARDS.md` |
| **RAG & CI Offline** | `ChromaStore` gọi `chroma-onnx-models.s3.amazonaws.com:443` bị `NetworkGuard` chặn khi thiếu ONNX cache | Trong test deterministic (`tests_rag.py`, `tests.py`), tiêm `DeterministicTestEmbeddingFunction()` và `ChromaStore(is_memory=True)` thay vì `DefaultEmbeddingFunction`. | `backend/ai_engine/tests_rag.py` |
| **Test Runner** | Test pass ở từng file riêng nhưng fail ngẫu nhiên theo ngày Thứ Hai hoặc thread nền chết muộn | Kiểm tra fixture ngày ISO theo `timezone.localtime()` (`curr_mon_noon - timedelta(days=4)`); `IsolatedDiscoverRunner` tự đồng bộ thread và hậu kiểm mạng. | `backend/config/tests_infra.py` |
| **IDE Python** | Editor gạch đỏ `from config.*` trong `backend/` | Mở workspace root cần có `./backend` trong `extraPaths` hoặc dùng relative import trong package `config`. | `.vscode/settings.json` (cục bộ) |
