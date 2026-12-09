# Frontend UI/UX Design System Specification

## 1. Bảng Màu Cốt Lõi (Aesthetic Dark Mode Palette)

| Tên Token | Mã Hex | Mục đích sử dụng |
| :--- | :--- | :--- |
| `--bg-canvas` | `#0B0F17` | Màu nền chính toàn trang (Deep Obsidian Dark) |
| `--bg-card` | `#131B2E` | Màu nền của các thẻ Card phân tích |
| `--bg-card-hover` | `#1C2640` | Hiệu ứng hover nổi trên các Card |
| `--spotify-primary` | `#1DB954` | Màu xanh lá nhận diện Spotify chính |
| `--accent-cyan` | `#00F2FE` | Màu nhấn gradient biểu đồ (Cyan neon) |
| `--accent-purple` | `#9B51E0` | Màu nhấn gradient cho AI Persona |
| `--text-primary` | `#F8FAFC` | Chữ chính (Trắng ngà sắc nét) |
| `--text-secondary` | `#94A3B8` | Chữ phụ, mô tả phụ (Muted Gray) |
| `--border-subtle` | `#1E293B` | Viền nhẹ phân tách các khối |

## 2. Typography & Font Hierarchy
- **Font gia đình:** `Plus Jakarta Sans` hoặc `Inter`, sans-serif.
- **H1 (Hero / Dashboard Header):** `text-3xl font-extrabold tracking-tight`
- **H2 (Section Header):** `text-xl font-bold tracking-tight text-white`
- **H3 (Card Title):** `text-base font-semibold text-slate-200`
- **Body & Captions:** `text-sm text-slate-400 font-normal`

## 3. Quy chuẩn Responsive Breakpoints
- **Mobile (< 640px, kiểm thử 320-430px):** Bố cục 1 cột (KPI 1 cột < 380px, 2 cột >= 380px), dropdown căn lề an toàn không tràn khung (`calc(100vw-1.5rem)`), bảng Heatmap Tháng tự co gọn không cuộn ngang, các bảng 24x7 và 53 tuần hiển thị hướng dẫn vuốt ngang rõ ràng và chọn ô bằng chạm/bàn phím (`<button aria-pressed>`).
- **Tablet (640px - 1023px):** Lưới 2 cột cho Quick Stats; Top Charts bố trí 2 cột (Top Tracks + Top Artists hàng 1, Top Albums mở rộng 2 cột bên trong hàng 2 để tránh cột trống lẻ hàng).
- **Desktop (>= 1024px):** Lưới 12 cột cho Radar (5/12) + Heatmap (7/12), lưới 3 cột đầy đủ cho Top Charts và 4 cột cho KPI Cards.

## 4. UI Primitives & Accessibility (`frontend/src/components/ui/`)
- Token hóa bằng `@theme` trong `frontend/src/index.css` (`--color-obsidian-bg`, `--color-obsidian-card`, `--color-obsidian-elevated`, `--color-obsidian-border`, `--color-spotify-green`, `--color-spotify-hover`, `--color-accent-ai`, `--color-accent-cyan`, `--color-text-main`, `--color-text-muted`).
- Shared primitives: `Card`, `Button`, `SegmentedControl`, `SectionHeader`, `Skeleton`, `SectionState` (`SectionErrorState`, `SectionEmptyState`).
- Hỗ trợ 4 trạng thái cho từng khu vực: Loading (Skeleton), Empty (trạng thái trống phân biệt rõ nguyên nhân), Error (cô lập lỗi từng section kèm nút Thử lại) và Success (null-safe).
- Tuân thủ `@media (prefers-reduced-motion: reduce)`, `<html lang="vi">`, `focus-visible:ring-2`, và điều hướng bàn phím cho Modal (`Escape`) và Heatmap (`<button>`).
