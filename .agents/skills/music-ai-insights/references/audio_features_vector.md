# Audio Features Vectorization Specification

> **Lưu ý đối chiếu (`C-05` / `REC-04`):** Công thức chuẩn hóa `tempo` bên dưới (`(BPM - 40) / 180`) khớp với cài đặt thực tế tại `backend/ai_engine/services/knn_recommender.py:18-22`. Tuy nhiên, Analytics Radar (`backend/analytics/services/calculations.py:525-526`) đang dùng `raw_tempo / 200.0`. Không mặc định phải hợp nhất hai công thức; đánh giá ngữ nghĩa từng module sẽ thực hiện tại `M3-S2.6` / `M6-S7.2` (`D08`).

## 1. Định nghĩa Vector Không gian Thuộc tính Âm thanh (5D Feature Vector)
Mỗi bài hát trong bảng `Track` được biểu diễn dưới dạng vector 5 chiều:
$$ \vec{v} = [x_1, x_2, x_3, x_4, x_5] $$

Trong đó:
1. $x_1$ - **Danceability**: Khả năng nhảy theo nhạc (0.0 đến 1.0).
2. $x_2$ - **Energy**: Mức độ sôi động, âm lượng, tốc độ cảm nhận (0.0 đến 1.0).
3. $x_3$ - **Valence**: Sắc thái cảm xúc âm nhạc (0.0 = buồn/u uất, 1.0 = vui tươi/hạnh phúc).
4. $x_4$ - **Acousticness**: Tỷ lệ âm thanh mộc (0.0 = điện tử, 1.0 = mộc/acoustic).
5. $x_5$ - **Normalized Tempo**: Tốc độ nhịp tim của bài hát, chuẩn hóa từ dải 40 - 220 BPM về miền `[0.0, 1.0]`:
   $$ x_5 = \min\left(\max\left(\frac{\text{BPM} - 40}{180}, 0.0\right), 1.0\right) $$

## 2. Tiêu chuẩn Khoảng cách (Distance Metric)
* **Khoảng cách Cosine (Cosine Distance):**
  $$ \text{Distance}(u, v) = 1 - \frac{u \cdot v}{\|u\|_2 \|v\|_2} $$
* Khoảng cách Cosine đo lường "góc định hướng" của phong cách bài hát mà không bị ảnh hưởng bởi độ lệch biên độ tuyệt đối.
* Điểm số tương đồng (Similarity Score):
  $$ \text{Similarity} = 1.0 - \text{Distance} $$
