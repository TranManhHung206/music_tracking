---
name: frontend-analytics-ui
description: "Thiết kế giao diện Dark Mode, tích hợp trực quan hóa dữ liệu biểu đồ Recharts/D3 (Radar, Heatmap, Bar Chart Race) và tạo ảnh chia sẻ Shareable Cards trong frontend/."
---

# Frontend Analytics UI Skill

> **Trạng thái:** `stale` — Một số ví dụ/tài liệu tham chiếu đã cũ; bắt buộc kiểm tra `frontend/src/` trước khi áp dụng. Sẽ đồng bộ đầy đủ tại `M4`.
> **Lưu ý thực tế:** Các hooks hiện tại là `useAuthSession`, `useDashboardData`, `useDashboardPeriod`, `useSpotifySync`; `BarChartRace` đã gỡ khỏi UI; `ShareableCard` dùng **`html2canvas-pro`** (hỗ trợ `oklch` của Tailwind v4) với 4 tỷ lệ (`9:16`, `4:5`, `1:1`, `16:9`); không được phép fallback sang mock data khi API lỗi ở phiên đã đăng nhập (`C-01`).

Kỹ năng này hướng dẫn xây dựng giao diện người dùng và trực quan hóa dữ liệu nghe nhạc cho ứng dụng React 19 (Vite 8 + TypeScript + Tailwind v4) tại thư mục `frontend/`.

---

## Workflow Chuẩn Hóa

1. **Thiết lập Design System & Dark Mode Tokens:** Cấu hình token trong `frontend/src/index.css` theo `references/ui_ux_design_system.md` (`#0B0F17`, `#1DB954`, `#131B2E`).
2. **Tích hợp Auth Hook & Isolation Live/Demo:** Kiểm tra `useAuthSession` (`exchange_code`), `useDashboardData`, `useDashboardPeriod`, `useSpotifySync`. Phiên Live khi lỗi API phải hiển thị lỗi theo section kèm Retry; Demo Mode chỉ opt-in.
3. **Phát triển Biểu Đồ Thích Ứng & Cards:** `RadarChartComponent`, `ListeningHeatmap` (Tuần 7x24 / Tháng lịch / Năm 53x7), `WeeklyComparisonChart`, `GenreDistribution`, Top Lists, `MusicFactsSection`, `PersonaCard`.
4. **Phát triển Hybrid Assistant UI:** `CodebaseAssistantSection`, `MarkdownMessage` (GFM an toàn, không dùng `dangerouslySetInnerHTML`), `AssistantMessageItem`.
5. **Xuất Thẻ Chia Sẻ (`ShareableCard`):** Dùng `html2canvas-pro` với 4 tỷ lệ (`9:16`, `4:5`, `1:1`, `16:9`) và `pixelRatio: 2` (không dùng `html2canvas` thường hay `html-to-image` vì lỗi `oklch`).
6. **Chạy kiểm tra nghiệm thu:** Thực thi `npm run lint`, `npm test`, `npm run build` và script kiểm tra bổ trợ:
   ```powershell
   python .agents/skills/frontend-analytics-ui/scripts/verify_frontend_ui.py
   ```
   *Yêu cầu hoàn thành:* Lint/test/build pass và script trả exit code = 0 (không dựa vào chuỗi chữ đơn lẻ; kiểm tra hành vi runtime thuộc `M4`).
