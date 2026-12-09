# Chart Integration Specifications (Recharts & D3)

## 1. Biểu đồ Radar (Audio Features)
- **Thư viện:** `recharts` (`ResponsiveContainer`, `RadarChart`, `PolarGrid`, `PolarAngleAxis`, `Radar`, `Tooltip`).
- **Data Key:** `attribute` (nhãn trục: Valence, Energy, Danceability, Acousticness, Tempo) và `score` (dải giá trị 0.0 đến 1.0).
- **Styling:**
  - `PolarGrid`: `stroke="#334155"` (slate viền mờ)
  - `PolarAngleAxis`: `stroke="#94A3B8"`, `tick={{ fill: '#94A3B8', fontSize: 12 }}`
  - `Radar`: `stroke="#1DB954"`, `fill="#1DB954"`, `fillOpacity={0.4}`

---

## 2. Biểu đồ Listening Heatmap (7x24 Matrix)
- **Kỹ thuật:** Custom CSS Grid hoặc SVG Canvas trực tiếp.
- **Dải màu (Heat Intensity Scales):**
  - Mức 0 (0 lượt): `#1E293B` (slate rỗng)
  - Mức 1 (1 - 5 lượt): `#064E3B` (xanh lục sẫm)
  - Mức 2 (6 - 15 lượt): `#047857` (xanh lục vừa)
  - Mức 3 (16 - 30 lượt): `#10B981` (xanh lục sáng)
  - Mức 4 (> 30 lượt): `#34D399` (xanh lục neon rực rỡ)
- **Tương tác:** Hover vào từng ô sẽ hiện Tooltip: `Thứ 2 lúc 21:00: 35 lượt nghe`.

---

## 3. Biểu đồ Bar Chart Race (Top Artists Through Months)
- **Kỹ thuật:** `d3` hoặc React state interval animation kết hợp `framer-motion` / CSS Transition.
- **Cơ chế:**
  - Mỗi khung hình (frame) ứng với 1 tháng trong `timeline`.
  - Giữ lại Top 5 nghệ sĩ có `cumulative_plays` cao nhất tại mốc thời gian đó.
  - Vị trí cột (Y-axis) và độ dài cột (X-axis) chuyển đổi mượt mà bằng CSS `transform: translateY(...)` và `width` với `transition: all 400ms ease-in-out`.
  - Cung cấp thanh điều khiển: Nút Play/Pause và Slider kéo tua thời gian.
