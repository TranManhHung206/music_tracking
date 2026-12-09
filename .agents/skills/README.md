# HỆ THỐNG AGENT SKILLS - MUSIC TRACKING

Hệ thống Agent Skills được xây dựng theo nguyên tắc MECE (Mutually Exclusive, Collectively Exhaustive) nhằm trang bị cho AI Assistant (Agent) năng lực chuyên môn hóa cao, độc lập và chính xác theo từng phân hệ trong dự án Music Analytics Dashboard (Spotify Tracker & AI Insights).

---

## Bản Đồ Bộ Kỹ Năng (MECE Skill Registry)

| STT | Tên Kỹ Năng (Skill Name) | Phân Hệ Phụ Trách | Trạng Thái Hiện Hành | Mục Tiêu & Trách Nhiệm Kỹ Thuật | Script Bổ Trợ (Không Phải Gate Bắt Buộc) |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | [spotify-auth-users](spotify-auth-users/SKILL.md) | `backend/users/` | `stale — kiểm mã nguồn trước khi dùng (cập nhật M3)` | Quản lý Spotify OAuth 2.0 (`exchange_code`), mã hóa Token DB (Fernet: AES-128-CBC + HMAC-SHA256), auto-refresh, disconnect và timezone user. | `python .agents/skills/spotify-auth-users/scripts/verify_auth_config.py` |
| 2 | [spotify-tracker-pipeline](spotify-tracker-pipeline/SKILL.md) | `backend/tracker/` | `stale — kiểm mã nguồn trước khi dùng (cập nhật M3)` | Data pipeline thu thập Recently Played, Deduplication, DSP (`audio_dsp.py`), `features_source`, auto-sync và Celery Beat. | `python .agents/skills/spotify-tracker-pipeline/scripts/verify_tracker_pipeline.py` |
| 3 | [music-analytics-engine](music-analytics-engine/SKILL.md) | `backend/analytics/` | `stale — kiểm mã nguồn trước khi dùng (cập nhật M3/M6)` | Thống kê theo chu kỳ lịch cố định (`week`/`month`/`year`), Radar, Heatmap, Weekly Comparison, Genres và versioned cache (`bar-chart-race` đang legacy chờ gỡ ở `M6-LEGACY`). | `python .agents/skills/music-analytics-engine/scripts/verify_analytics_engine.py` |
| 4 | [music-ai-insights](music-ai-insights/SKILL.md) | `backend/ai_engine/` | `stale — kiểm mã nguồn trước khi dùng (cập nhật M5)` | Đa provider LLM (`llm_client.py`), AI Persona, KNN, Aura Music Detective (`facts_agent`), Codebase RAG (ChromaDB + BM25), Hybrid Assistant và `security_guard.py`. | `python .agents/skills/music-ai-insights/scripts/verify_ai_insights.py` |
| 5 | [frontend-analytics-ui](frontend-analytics-ui/SKILL.md) | `frontend/` (React 19 Vite TS) | `stale — kiểm mã nguồn trước khi dùng (cập nhật M4)` | Dark Mode, hooks tách lớp, Demo Mode opt-in, biểu đồ Recharts/Heatmap, Hybrid Assistant UI và `ShareableCard` (`html2canvas-pro`). | `python .agents/skills/frontend-analytics-ui/scripts/verify_frontend_ui.py` |
| 6 | [system-debug-verification](system-debug-verification/SKILL.md) | Toàn hệ thống | `active` *(wrapper ủy quyền `scripts/verify.py`)* | Chẩn đoán và kiểm định chuẩn qua `scripts/verify.py --profile deterministic` (offline/mocked mặc định theo `G-D07`). | `python scripts/verify.py --profile deterministic` |
| 7 | [system-security-audit](system-security-audit/SKILL.md) | Toàn hệ thống | `active (partial — runtime auth chờ M3)` | Kiểm toán tĩnh bổ trợ về secrets, serializer sanitization, 28 routes và Fernet qua `scripts/verification/security_check.py` (không thay thế runtime auth M3). | `python scripts/verification/security_check.py` |

---

## Trạng Thái `.agents/harness/` (Experimental / Unwired)

* Bộ tệp trong [../harness/](../harness/) (`guardrails.py`, `harness_middleware.py`, `test_harness.py`) hiện ở trạng thái **`experimental / unwired`**: chỉ là module thử nghiệm có unit test riêng, **không có cơ chế chặn tool call của coding agent ở runtime**.
* Phân biệt rõ với cơ chế bảo vệ runtime nằm bên trong sản phẩm: `backend/ai_engine/services/facts_agent/harness.py` và `backend/ai_engine/services/security_guard.py`.
* Theo quyết định `G-D02`, cổng kiểm định chính thức là `scripts/verify.py`; phần logic tái sử dụng của `.agents/harness/` sẽ được rà soát migrate tại `M7-G3.4`.

---

## Cấu Trúc Chuẩn Của Từng Skill

Mỗi Skill gồm 4 thành phần tách biệt:

```text
<skill-folder>/
├── SKILL.md             # Hướng dẫn AI: YAML Frontmatter + Workflow và trạng thái hiệu lực.
├── references/          # Tri thức chuyên sâu (kiểm tra với source code thực tế nếu skill đánh dấu stale).
├── scripts/             # Công cụ kiểm tra tĩnh bổ trợ (không thay thế Django/Node runtime tests).
└── examples/            # Mẫu tham khảo (không dùng làm hợp đồng API độc lập).
```

---

## Cơ Chế Nghiệm Thu (Verification Evidence Policy — Theo C-12 & G-D07)

Khi Agent nhận nhiệm vụ liên quan đến bất kỳ module nào:
1. Kiểm tra cột **Trạng Thái Hiện Hành**: nếu skill đang `stale`, bắt buộc đối chiếu trực tiếp mã nguồn thật và hợp đồng test thay vì tin nguyên văn tài liệu tham chiếu cũ.
2. Không sử dụng chuỗi chữ `"PASSED"` trong stdout làm bằng chứng hoàn thành duy nhất. Tiêu chuẩn hoàn thành đòi hỏi **exit code = 0**, không nuốt lỗi, và quan sát trực tiếp kết quả chạy qua `scripts/verify.py` (phân biệt `mandatory` vs `optional` checks).
3. Các kiểm thử deterministic chạy **offline/mocked mặc định** (`G-D07`), không yêu cầu API key LLM trả phí thật.

---

## Lệnh Kiểm Tra Chuẩn Toàn Bộ Hệ Thống

```powershell
# Canonical deterministic verification (mặc định chuẩn M1+)
.\.venv\Scripts\python.exe scripts\verify.py --profile deterministic
# Kiểm tra nhanh
.\.venv\Scripts\python.exe scripts\verify.py --profile fast
```

Hoặc chạy kiểm tra tĩnh **bổ trợ** cho từng Skill riêng lẻ (các script thuộc skill `stale` chỉ hỗ trợ kiểm tra cục bộ, **không phải** mandatory product acceptance gates thay thế `scripts/verify.py`):

```powershell
python .agents/skills/spotify-auth-users/scripts/verify_auth_config.py
python .agents/skills/spotify-tracker-pipeline/scripts/verify_tracker_pipeline.py
python .agents/skills/music-analytics-engine/scripts/verify_analytics_engine.py
python .agents/skills/music-ai-insights/scripts/verify_ai_insights.py
python .agents/skills/frontend-analytics-ui/scripts/verify_frontend_ui.py
python .agents/skills/system-security-audit/scripts/verify_system_security.py
```
