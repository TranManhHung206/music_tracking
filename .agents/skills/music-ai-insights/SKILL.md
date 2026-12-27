---
name: music-ai-insights
description: "Tích hợp Google Gemini API phân tích tâm lý & cá tính nghe nhạc (AI Music Persona) và thuật toán KNN scikit-learn gợi ý bài hát theo thuộc tính âm thanh trong app backend/ai_engine."
---

# Music AI Insights Skill

> **Trạng thái:** `stale` — Đặc tả dưới đây mới phản ánh một phần nhỏ của `backend/ai_engine/`; bắt buộc kiểm tra source code thực tế (`backend/ai_engine/`, `backend/config/containment.py`) trước khi áp dụng. Sẽ tách tuyến capability và đồng bộ đầy đủ tại `M5`.
> **Lưu ý thực tế:** Khi `SPOTIFY_CONTAINMENT_ENABLED` bật (mặc định — `SPC-WP01b`), 8 endpoint `/api/ai/` (trừ `assistant/session/clear/`) trả HTTP 503 (`code: "SPOTIFY_CONTAINMENT"`) sau bước 401/403; mọi lời gọi LLM egress (`ensure_llm_egress_allowed`), KNN, persona, facts, trợ lý, RAG (`get_rag_service`, `CodebaseRAGService`, `search_codebase`, `evals/run_eval.py`) và 3 hàm ghi bộ nhớ trợ lý đều bị chặn (`clear_session` luôn hoạt động). Hệ thống hỗ trợ đa provider (`openai_compatible`, `groq`, `gemini` qua `llm_client.py`), gồm Aura Music Detective (`facts_agent/`), Codebase RAG (**ChromaDB + BM25**, `rag/`), Hybrid Assistant (bộ nhớ 2 lớp + sub-tools, `assistant/`) và `security_guard.py`. Theo `G-D07`, mọi kiểm thử deterministic phải chạy **offline/mocked**, không yêu cầu API key LLM thật.

Kỹ năng này hướng dẫn phân hệ trí tuệ nhân tạo cho ứng dụng `backend/ai_engine`.

---

## Workflow Chuẩn Hóa

1. **Cấu hình Multi-Provider LLM Client:** Kiểm tra `backend/ai_engine/services/llm_client.py` và biến môi trường theo `AI_PROVIDER` (`openai_compatible`, `groq`, `gemini`), bao gồm circuit breaker và fallback heuristic. Không giả định chỉ dùng `GEMINI_API_KEY`.
2. **Thiết lập System Prompt & Structured Output:** Kiểm tra `ai_persona.py`, `facts_agent/` và `assistant/` cho schema JSON và validation.
3. **Chuẩn hóa Vector Audio Features (KNN):** Vector 5 chiều `[danceability, energy, valence, acousticness, tempo_normalized]` trong `knn_recommender.py` (`(BPM - 40) / 180` — lưu ý đối chiếu `D08` với Radar).
4. **Triển khai Thuật toán KNN Recommendation:** `NearestNeighbors` (`scikit-learn`, `cosine`) trong `knn_recommender.py` (kiểm tra chính sách truy cập `D01` tại `M3-S1.1`).
5. **Hybrid Assistant, Facts Agent & Codebase RAG:** Kiểm tra `facts_agent/harness.py`, `assistant/service.py`, `rag/` (ChromaDB + BM25, allowlist trong `rag/ingestion/pipeline.py`) và `security_guard.py`.
6. **Chạy kiểm tra nghiệm thu (Offline Default):** Ưu tiên chạy qua canonical CLI (`python scripts/verify.py --profile deterministic`) hoặc test cô lập của `ai_engine` (`python backend/manage.py test ai_engine --settings=config.settings_test`) không gọi provider trả phí thật; script dưới đây thuộc skill `stale`, **chỉ mang tính bổ trợ**, không phải mandatory product acceptance gate:
   ```powershell
   python .agents/skills/music-ai-insights/scripts/verify_ai_insights.py
   ```
   *Yêu cầu hoàn thành:* Kiểm thử runtime đạt pass và script trả exit code = 0 (không dựa vào chuỗi chữ đơn lẻ).
