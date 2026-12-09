# Shareable Card Export Specification

> **Trạng thái:** `stale (cập nhật một phần tại M0)` — Kiểm tra `frontend/src/components/cards/ShareableCard.tsx` trước khi chỉnh sửa.

## 1. Mục Đích & Trải Nghiệm Người Dùng
Cho phép người dùng xuất hình ảnh tóm tắt cá tính âm nhạc (AI Persona) và Top nghệ sĩ để chia sẻ lên mạng xã hội.

## 2. Kích Thước Khung Hình Chuẩn (Social Aspect Ratios)
Mã nguồn thực tế hỗ trợ 4 tỷ lệ khung hình:
* **Story Format:** `9:16`
* **Portrait Post Format:** `4:5`
* **Square / Post Format:** `1:1`
* **Banner / Landscape Format:** `16:9`

## 3. Công Nghệ Triển Khai (`C-09`)
- Thư viện thực tế đang dùng: **`html2canvas-pro`** (bắt buộc để hỗ trợ màu `oklch` trong Tailwind CSS v4; `html2canvas` chuẩn và `html-to-image` bên dưới là tham chiếu cũ không dùng trong sản phẩm).
- Ảnh bìa phải dùng `crossOrigin="anonymous"` để tránh canvas CORS tainting.

```typescript
// Ví dụ tham chiếu cũ (KHÔNG dùng cho Tailwind v4 oklch; xem ShareableCard.tsx dùng html2canvas-pro)
import { toPng } from 'html-to-image';

export async function exportCardAsImage(nodeElement: HTMLElement, fileName: string) {
  try {
    const dataUrl = await toPng(nodeElement, { quality: 0.95, pixelRatio: 2 });
    const link = document.createElement('a');
    link.download = `${fileName}.png`;
    link.href = dataUrl;
    link.click();
  } catch (err) {
    console.error('Failed to export card image', err);
  }
}
```

## 4. Các Yếu Tố Bắt Buộc Trên Thẻ
1. Logo & Tên ứng dụng `Music Analytics Tracker`.
2. Tên người dùng và Avatar Spotify.
3. Danh hiệu cá tính AI Persona (ví dụ: *The Late-Night Sonic Rebel*).
4. Top 3 nghệ sĩ / bài hát được nghe nhiều nhất.
5. Biểu đồ Radar thu nhỏ hoặc mini audio stats.
6. Footer: "Generated with Spotify Tracker & AI Insights".
