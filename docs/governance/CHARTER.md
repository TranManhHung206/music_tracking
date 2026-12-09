# Project Charter — MusicTrack

- **Doc ID:** `GOV-CHT`
- **Trạng thái:** `active`
- **Chủ sở hữu:** Project Owner

---

## 1. Mục Tiêu Sản Phẩm (Vision)

MusicTrack là hệ thống thu thập, lưu trữ và phân tích lịch sử nghe nhạc cá nhân từ Spotify (Music Analytics Dashboard), kết hợp trực quan hóa thói quen nghe nhạc theo lịch chuẩn và các tính năng AI hỗ trợ giải thích dữ liệu nghe nhạc của chính người dùng.

---

## 2. Chức Năng Cốt Lõi Theo Hiện Trạng (`as-built`)

1. **Xác thực Spotify OAuth 2.0 & Quản lý phiên (`backend/users`):**
   - Khởi tạo đăng nhập OAuth, nhận callback và cấp `exchange_code` dùng một lần để đổi sang token xác thực.
   - Mã hóa `access_token` và `refresh_token` bằng Fernet (AES-128-CBC + HMAC-SHA256) trước khi lưu cơ sở dữ liệu; lưu múi giờ hồ sơ người dùng.
2. **Thu thập & Đồng bộ lịch sử nghe (`backend/tracker`):**
   - Thu thập `Recently Played`, xử lý chống trùng lặp theo `(user, played_at)`, làm giàu thuộc tính âm thanh (`audio_dsp.py`) và theo dõi nguồn thuộc tính (`features_source`).
   - Hỗ trợ đồng bộ thủ công và lịch định kỳ qua Celery Beat (tùy cấu hình môi trường).
3. **Thống kê & Trực quan hóa (`backend/analytics`, `frontend/`):**
   - Tính toán thống kê theo chu kỳ lịch (`week`/`month`/`year`), biểu đồ Radar Audio Features, Heatmap 24x7 và 53 tuần, Top Tracks/Artists/Albums, so sánh tuần, phân bố thể loại và xuất thẻ chia sẻ (`ShareableCard` qua `html2canvas-pro`).
4. **AI Insights & Assistant (`backend/ai_engine`):**
   - Hỗ trợ đa provider (`openai_compatible`, `groq`, `gemini`), AI Music Persona, KNN song recommendations, Aura Music Detective (`facts_agent/`), Hybrid Assistant (`assistant/`) và Codebase RAG nội bộ (`rag/`, sử dụng ChromaDB + BM25).

---

## 3. Phạm Vi & Non-Goals Hiện Hành

### Trong phạm vi (In-Scope)
- Ổn định hạ tầng kiểm định, quản trị kỹ thuật (`M0`–`M2`), bảo mật và toàn vẹn dữ liệu (`M3`), độ tin cậy Frontend (`M4`), độ tin cậy AI và tích hợp hệ thống (`M5`), đánh giá và sẵn sàng vận hành (`M6`–`M7`).
- Đảm bảo **tính đúng đắn sản phẩm, an toàn dữ liệu và tính tái lập** trước khi mở rộng thêm tính năng AI mới.

### Ngoài phạm vi & Non-Goals
- **Không** coi hệ thống là đã sẵn sàng production/public chỉ vì vượt qua kiểm định local hoặc deterministic CI (`local/dev only` cho tới khi hoàn tất hardening và review phát hành ở `M6`).
- **Không** mở rộng thêm roadmap tính năng sản phẩm mới ngoài chương trình Stabilization & Engineering Governance khi chưa hoàn thành các mốc bảo mật/toàn vẹn dữ liệu.
- **Không** tự ý triển khai các đề xuất tương lai chưa phê duyệt (như *Music Metadata Enrichment Engine* hay mở rộng RAG corpus).
- **Endpoint kế thừa `/api/analytics/bar-chart-race/`:** Đã chốt loại bỏ theo `G-D04`, giữ nguyên lộ trình gỡ bỏ tại `M6-LEGACY` (không xóa vội trong `M2`).
