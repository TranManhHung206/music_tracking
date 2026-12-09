---
trigger: model_decision
description: "Quy tắc miền Frontend (React 19, Vite 8, TypeScript, Tailwind CSS v4, Recharts, html2canvas-pro, Live/Demo isolation) — chỉ nạp khi làm việc trong frontend/."
---

# Frontend Domain Rules (L1 — Advisory Scoped)

> **Cơ chế nạp:** `trigger: model_decision` (khuyến nghị, không thay thế định tuyến tường minh ở `AGENTS.md`). Bổ sung cho [../../docs/standards/CODING_STANDARDS.md](../../docs/standards/CODING_STANDARDS.md); không ghi đè chính sách bảo mật hoặc `C-01`.

1. **Ma trận 4 trạng thái dữ liệu & Cô lập Live/Demo (`C-01`):**
   - Mọi component/hook dữ liệu phải xử lý đủ: **Loading**, **Empty**, **Error** (cô lập theo khu vực + nút Thử lại) và **Success** (`Array.isArray()`, `?.`, fallback giá trị rỗng an toàn).
   - Khi API trả 401/429/5xx hoặc lỗi mạng ở phiên Live đã đăng nhập, tuyệt đối không fallback sang `demoData`.
2. **Type Safety (`G-D06`):**
   - Duy trì TypeScript interfaces khớp với response Backend (`frontend/src/types/`).
   - `frontend/tsconfig.app.json` hiện chưa bật `"strict": true` (chờ `M4-STRICT`); không tự bật strict hàng loạt hoặc chèn `any`/`@ts-ignore` để lách lỗi.
3. **Thẩm mỹ Dark Mode & Thư viện tương thích:**
   - Màu chuẩn: nền `#0B0F17`, card `#131B2E` (`border-slate-800`), nhấn `#1DB954`. Dùng `lucide-react`, không dùng emoji trong UI text.
   - Biểu đồ Recharts bọc trong `ResponsiveContainer` với Dark Tooltip; dùng `useMemo` cho Heatmap 168/371 ô.
   - Xuất ảnh `ShareableCard`: dùng **`html2canvas-pro`** (tương thích màu `oklch` của Tailwind CSS v4).
4. **An toàn Client & Kiểm định Frontend:**
   - Không dùng `dangerouslySetInnerHTML`; chỉ dùng biến môi trường công khai tiền tố `VITE_*`; xóa sạch token ở client khi logout.
   - Chạy `npm run lint`, `npx tsc --noEmit` (cho `app`, `node`, `tests`), `npm test`, `npm run test:coverage` và `npm run build` (hoặc qua `scripts/verify.py`).
