# Engineering Principles

- **Doc ID:** `GOV-PRI`
- **Trạng thái:** `active`
- **Nguồn chuẩn hóa:** `M2-CHARTER` (`G2.1`)

---

Mười nguyên tắc kỹ thuật bắt buộc làm chuẩn tham chiếu khi thiết kế, sửa lỗi và review mọi thay đổi trong MusicTrack:

1. **Correctness Before Optimization (`Đúng đắn trước tối ưu`):**
   Không tối ưu hiệu năng hoặc làm đẹp bề mặt trên dữ liệu sai, schema mơ hồ hoặc phân quyền thiếu an toàn.
2. **Privacy & Security by Design (`Bảo mật và riêng tư theo thiết kế`):**
   Zero-leakage bí mật và token, tách biệt tuyệt đối dữ liệu giữa các người dùng, vệ sinh log và từ chối mở rộng truy cập khi chưa có kiểm chứng.
3. **Evidence Before Claims (`Bằng chứng trước tuyên bố`):**
   Mọi khẳng định hoàn thành phải dựa trên exit code thực tế, đầu ra công cụ quan sát được và artifact khớp phiên chạy; không dựa vào suy đoán hoặc chuỗi `"PASSED"` đơn lẻ.
4. **Minimal Necessary Change (`Thay đổi tối thiểu cần thiết`):**
   Không refactor diện rộng ngoài phạm vi ticket hoặc sửa đổi cấu hình ngoài phần được phê duyệt.
5. **Explicit Provenance (`Minh bạch nguồn gốc dữ liệu`):**
   Mọi chỉ số phân tích, thuộc tính âm thanh (`features_source`) hoặc trích dẫn AI phải phân biệt rõ dữ liệu thật, dữ liệu ước lượng và chế độ demo.
6. **Deterministic Computations Before LLM Interpretation (`Tính toán tất định trước diễn giải LLM`):**
   Mọi phép thống kê số học, lọc ngày và ranh giới quyền hạn phải thực hiện bằng mã tất định; không giao cho LLM tự bịa hoặc tính thay DB.
7. **Graceful Degradation (`Hạ cấp có kiểm soát`):**
   Khi dịch vụ ngoài (Spotify, LLM provider, Redis tùy chọn) gián đoạn, hệ thống phải cô lập lỗi rõ ràng và giữ ổn định phần còn lại.
8. **No Silent Failure & No Silent Mock Fallback (`Không im lặng trước lỗi và không tự rơi về mock`):**
   Không nuốt exception để trả PASS giả; ở phiên Live đã đăng nhập, tuyệt đối không tự chuyển sang mock data khi API lỗi.
9. **Testability & Offline Determinism (`Khả năng kiểm thử ngoại tuyến`):**
   Bài kiểm thử chuẩn mặc định phải chạy được trong môi trường cô lập không gọi mạng ngoài hoặc LLM trả phí (`G-D07`).
10. **Maintainability & Single Source of Truth (`Khả năng bảo trì và một nguồn chân lý`):**
    Mỗi quy định kỹ thuật chỉ có một nguồn canonical trong `docs/`; tài liệu hướng dẫn agent và runbooks dẫn chiếu về nguồn chuẩn thay vì sao chép lặp lại.
