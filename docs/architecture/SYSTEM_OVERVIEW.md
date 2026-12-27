# System Architecture Overview (`as-built` Baseline)

- **Doc ID:** `ARC-SYS`
- **Trạng thái:** `active` (Baseline `M2-ARCH` tại `main` revision `2acd70ad12b9bb2011528d1c8556630823627063`)
- **Nguyên tắc:** Mô tả đúng implementation đang chạy (`as-built`), tách bạch với các mục tiêu chỉnh sửa tại `M3`–`M6` (`target` / `pending`).

---

## 1. Kiến Trúc Tổng Quan & Thành Phần

```text
+--------------------------+        HTTPS / JSON + Bearer Token        +-----------------------------------+
| Frontend (React 19 SPA)  | <---------------------------------------> | Backend API (Django 5 + DRF)      |
| Vite 8 + TS + Tailwind v4|          + X-Timezone Header              | users / tracker / analytics / ai  |
+--------------------------+                                           +-----+--------------+--------------+
                                                                             |              |
                                      +--------------------------------------+              +----------------------------------+
                                      |                                                                                        |
                                      v                                                                                        v
                       +-----------------------------+                                                          +-----------------------------+
                       | Local/Target Stores         |                                                          | External Services & Workers |
                       | - SQLite (dev) / PostgreSQL |                                                          | - Spotify Web API (OAuth)   |
                       | - LocMemCache / Redis       |                                                          | - OpenAI-compat/Groq/Gemini |
                       | - ChromaDB + BM25 (RAG)     |                                                          | - Celery Worker/Beat (opt.) |
                       +-----------------------------+                                                          +-----------------------------+
```

- **Frontend (`frontend/`):** Manifest sau PR #35 (`79e79e45`): React `^19.2.7`, Vite `^8.4.2`, TypeScript (`~6.0.2`, `tsconfig.app.json` chưa bật `strict: true` — chờ `M4-STRICT`), Tailwind CSS v4 (`@tailwindcss/vite` `^4.3.3`), Axios `^1.20.0`, Recharts `^3.10.1`, `html2canvas-pro` `^2.5.1`, `react-markdown` `^10.1.0`. Resolved versions theo `frontend/package-lock.json`.
- **Backend (`backend/`):** Manifest sau PR #35: Django `>=5.2.17,<6.0`, DRF `>=3.18.2`, `cryptography>=50.0.2,<51.0.0` (Fernet: AES-128-CBC + HMAC-SHA256), `celery`/`redis`/`django-celery-beat`, `scikit-learn`/`pandas`/`numpy`, `librosa`/`soundfile`/`av`, `chromadb>=1.5.0` + `rank-bm25>=0.2.2`, `groq`/`google-genai`; `requirements.txt` tự nạp `requirements-security-constraints.txt`. Không thay đổi kiến trúc; [residual risk và audit reconciliation](../governance/RECONCILIATION_AND_TECH_DEBT.md#6-reconciliation-sau-merge-ngay-2026-12-13) vẫn cần theo dõi.
- **Verification Infrastructure (`scripts/`):** Canonical CLI [../../scripts/verify.py](../../scripts/verify.py) (profiles `fast`, `deterministic`), [../../pyproject.toml](../../pyproject.toml) (`coverage.py` + `ruff`), [../../frontend/vitest.config.ts](../../frontend/vitest.config.ts), `.github/workflows/ci.yml`.

---

## 2. Ranh Giới Module & Luồng Dữ Liệu Chính (`as-built`)

### 2.1. Xác Thực & Người Dùng (`backend/users/`)
- **Luồng OAuth (`as-built`):** `/api/users/spotify/login/` khởi tạo state với scope tối thiểu `user-read-recently-played` -> `/api/users/spotify/callback/` đổi token Spotify (không lộ body phản hồi lỗi), giữ nguyên `email`/`country` cũ nếu `/v1/me` không trả về, mã hóa `access_token` và `refresh_token` bằng Fernet (`FERNET_SECRET_KEY`), chỉ kích hoạt nền `_dispatch_initial_sync(user)` khi `SPOTIFY_CONTAINMENT_ENABLED` tắt, và redirect về Frontend kèm `exchange_code` dùng một lần -> Frontend gọi `POST /api/users/spotify/exchange/` nhận DRF Token. `refresh_spotify_tokens` dùng UPDATE có điều kiện theo `is_sync_active=True` và `encrypted_refresh_token` ban đầu; `get_spotify_session` dùng `User-Agent: MusicTrack/1.0`.
- **Lưu ý `target` (`M3`):** Chuyển `exchange_code` consume sang atomic operation trên supported store (`M3-S1.3`), hoàn thiện semantics `logout/` (`D04`, `M3-S1.4`), và chuyển sync ban đầu sang worker post-commit (`M3-S2.1`).

### 2.2. Thu Thập & Làm Giàu Lịch Sử Nghe (`backend/tracker/`)
- `SPOTIFY_CONTAINMENT_ENABLED` (mặc định bật tại `backend/config/containment.py`, chỉ `false`/`0` mới tắt) khóa đồng bộ Spotify, làm giàu Deezer/iTunes, ước lượng heuristic và làm rỗng `CELERY_BEAT_SCHEDULE`. Đây là biện pháp giảm rủi ro tạm thời (`SPC-WP01` lát 1a).
- Endpoint `/v1/audio-features` đã bị gỡ vĩnh viễn (`features_source="spotify"` của dữ liệu cũ được giữ nguyên). HTTP 429 có lý do `QUOTA_EXCEEDED` ném `SpotifyQuotaExceededError` (dừng ngay, không retry/sleep; `ManualSyncView` trả 429 `SPOTIFY_QUOTA_EXCEEDED`).
- `POST /api/tracker/sync/` trả HTTP 503 (`code: "SPOTIFY_CONTAINMENT"`) khi cờ bật; khi cờ tắt, các tác vụ/CLI chỉ chọn hồ sơ `is_sync_active=True`, kiểm tra lại trạng thái DB trước mỗi giai đoạn mạng/ghi lịch sử và xóa cache analytics nếu đã ghi `ListeningHistory`.
- **Lưu ý `target` (`M3`):** Chuẩn hóa identity, deduplication, retry và concurrency đa worker (`D06`, `M3-S2.2`).

### 2.3. Phân Tích & Bộ Nhớ Đệm (`backend/analytics/`)
- Hỗ trợ chu kỳ lịch cố định (`week`/`month`/`year`), tính tổng hợp ORM cấp DB, dùng versioned cache (`analytics_ver:{user_id}` trong `caching.py`) và bộ lọc `vietnamese_artist.csv` (`is_vpop`). Khi `SPOTIFY_CONTAINMENT_ENABLED` bật, `register_unclassified_artists_batch` trả `0` trước khi thay đổi bộ nhớ hoặc tạo/ghi CSV, và lệnh `sync_missing_artists_to_csv` thoát ngay.
- **Lưu ý `target` (`M3` / `M6`):** Kiểm chứng timezone trong cache key và freshness cross-module (`D07`, `D08`, `M3-S2.3`–`S2.6`); `/api/analytics/bar-chart-race/` đang ở trạng thái legacy chờ gỡ bỏ theo `G-D04` (`M6-LEGACY`).

### 2.4. AI Engine & Codebase RAG (`backend/ai_engine/`)
- **LLM Client:** Đa provider (`openai_compatible`, `groq`, `gemini`) qua `llm_client.py`; deterministic tests dùng `settings_test.py` + mock boundary (`G-D07`).
- **Các phân hệ:** AI Music Persona, KNN song recommendations (chuẩn hóa tempo tuyến tính riêng khác với Analytics Radar — xem `REC-04`), Aura Music Detective (`facts_agent/`), Hybrid Assistant (`assistant/`), và Codebase RAG nội bộ (`rag/`: ChromaDB + BM25, `IngestionPipeline` áp dụng allowlist nhất quán ở cả `run()` và `chunk_single_file()` chỉ quét `backend/**/*.py` + root `README.md`, loại trừ `CONTRIBUTING.md`, `SECURITY.md`, `docs/`, `.agents/`, `owner_md/`, `.env`).
- **Lưu ý `target` (`M3` / `M5` / `M6`):** Đánh giá chính sách KNN catalog (`D01`), chính sách endpoint `/api/ai/codebase/query/` (`D02`), AI schema/circuit breaker (`D09`/`D10`, `M5A`) và đánh giá dataset 20 câu golden (`M6A`).

---

## 3. Danh Mục API Endpoints Hiện Hữu (`as-built` — 28 Routes)

| Nhóm app | Đường dẫn (`path`) | Methods | View Class | `permission_classes` hiện tại |
| :--- | :--- | :--- | :--- | :--- |
| `users` | `/api/users/spotify/login/` | `GET` | `SpotifyLoginView` | `AllowAny` |
| `users` | `/api/users/spotify/callback/` | `GET` | `SpotifyCallbackView` | `AllowAny` |
| `users` | `/api/users/spotify/exchange/` | `POST` | `SpotifyExchangeCodeView` | `AllowAny` |
| `users` | `/api/users/spotify/disconnect/` | `POST` | `DisconnectSpotifyView` | `IsAuthenticated` |
| `users` | `/api/users/me/` | `GET` | `CurrentUserView` | `IsAuthenticated` |
| `users` | `/api/users/logout/` | `POST` | `LogoutView` | `AllowAny` *(chờ review `D04` ở `M3-S1.4`)* |
| `tracker` | `/api/tracker/sync/` | `POST` | `ManualSyncView` | `IsAuthenticated` |
| `tracker` | `/api/tracker/history/` | `GET` | `ListeningHistoryListView` | `IsAuthenticated` |
| `tracker` | `/api/tracker/status/` | `GET` | `TrackerStatusView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/summary/` | `GET` | `SummaryAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/top-tracks/` | `GET` | `TopTracksAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/top-artists/` | `GET` | `TopArtistsAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/top-albums/` | `GET` | `TopAlbumsAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/radar/` | `GET` | `RadarFeaturesAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/heatmap/` | `GET` | `HeatmapAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/bar-chart-race/` | `GET` | `BarChartRaceAnalyticsView` | `IsAuthenticated` *(legacy `G-D04`, gỡ tại `M6-LEGACY`)* |
| `analytics` | `/api/analytics/weekly-comparison/` | `GET` | `WeeklyComparisonAnalyticsView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/genres/` | `GET` | `GenreDistributionView` | `IsAuthenticated` |
| `analytics` | `/api/analytics/periods/` | `GET` | `CalendarPeriodsListView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/persona/generate/` | `POST` | `PersonaGenerateView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/persona/latest/` | `GET` | `PersonaLatestView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/persona/history/` | `GET` | `PersonaHistoryView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/recommendations/` | `GET` | `SongRecommendationsView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/facts/` | `GET` | `MusicFactsView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/codebase/query/` | `POST` | `CodebaseQueryView` | `IsAuthenticated` *(known open finding `D02` chờ `M3-S1.2`)* |
| `ai_engine` | `/api/ai/codebase/index/` | `POST` | `CodebaseIndexView` | `IsAuthenticated, IsAdminUser` |
| `ai_engine` | `/api/ai/assistant/query/` | `POST` | `HybridAssistantQueryView` | `IsAuthenticated` |
| `ai_engine` | `/api/ai/assistant/session/clear/` | `POST, DELETE` | `HybridAssistantSessionClearView` | `IsAuthenticated` |
