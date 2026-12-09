# Architecture Decision Records (ADR Registry)

- **Doc ID:** `ADR-IDX`
- **Trạng thái:** `active`

---

## 1. Quy Ước Ghi Nhận ADR

- Mỗi quyết định kiến trúc quan trọng đã được Project Owner phê duyệt có một tệp riêng theo mẫu [0000-template.md](0000-template.md).
- Các ghi nhận hồi cứu cho kiến trúc được xây dựng từ trước chương trình ổn định phải gắn nhãn rõ **`reconstructed_from_evidence`** — **không** tự suy đoán ngày tháng hoặc lý do chưa có bằng chứng, và **không** gán nhãn `approved` cho quyết định còn đang `pending` (`D01`–`D11`).

---

## 2. Danh Mục Ghi Nhận Hiện Tại

| Mã | Chủ đề | Trạng thái | Nguồn bằng chứng |
| :--- | :--- | :--- | :--- |
| `G-D01`..`G-D07` | Bộ 7 quyết định quản trị nền tảng | `approved` (2026-11-26) | [DECISION_REGISTER.md](../governance/DECISION_REGISTER.md) |
| `HIST-01` | Spotify OAuth dùng một lần `exchange_code` & Fernet token | `reconstructed_from_evidence` *(chờ atomic harden tại `M3-S1.3`)* | `backend/users/views.py`, `backend/users/services/encryption.py` |
| `HIST-02` | Versioned Analytics Cache (`analytics_ver:{user_id}`) | `reconstructed_from_evidence` *(chờ timezone/freshness harden tại `M3-S2.3`/`S2.4`)* | `backend/analytics/services/caching.py` |
| `HIST-03` | Codebase RAG Hybrid Vector + Lexical (`ChromaDB + BM25`) | `reconstructed_from_evidence` *(chờ policy `D02` & eval `M6`)* | `backend/ai_engine/services/rag/` (`REC-01`) |
| `HIST-04` | Provenance thuộc tính âm thanh (`features_source`) | `reconstructed_from_evidence` | `backend/tracker/models.py`, `backend/tracker/services/audio_dsp.py` |
