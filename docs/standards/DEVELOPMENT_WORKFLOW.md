# Development Workflow, DoR/DoD & Documentation Synchronization Gate

- **Doc ID:** `STD-WFL`
- **Trạng thái:** `active`

---

## 1. Quy Trình Thực Thi Chuẩn (`Plan-First vs Lightweight Task`)

- **Lightweight task (fix nhỏ, scope rõ trong ticket đã giao):** Đọc rule miền liên quan, xác định phạm vi tối thiểu, tái hiện/viết regression test, sửa code, chạy check liên quan (`scripts/verify.py --profile fast` hoặc test mục tiêu), báo cáo theo DoD rút gọn.
- **Task có rủi ro / Feature / Contract / Schema / AI / Governance:** Bắt buộc áp dụng **Plan-First Approval Gate** — trình bày kế hoạch triển khai trực tiếp trong câu trả lời để Project Owner phê duyệt trước khi sửa mã nguồn. Không tự tạo file `.md` kế hoạch ngoài phạm vi được duyệt.

---

## 2. Definition of Ready (DoR)

Một task chỉ sẵn sàng triển khai khi đáp ứng đủ các điều kiện sau:
1. Có mục tiêu, phạm vi `in-scope` / `out-of-scope` và tiêu chí nghiệm thu rõ ràng.
2. Các quyết định tiên quyết liên quan (`G-D01`–`G-D07`, `D01`–`D11`) đã được xác định trạng thái; nếu vướng quyết định `pending`, dừng để Owner chốt thay vì tự đoán.
3. Đã rà soát mã nguồn/tài liệu hiện hành để tránh trùng lặp hoặc lệch contract.
4. Có kế hoạch kiểm thử theo nguyên tắc `offline/mocked` mặc định (`G-D07`) và xác định danh sách cache/contract có nguy cơ bị ảnh hưởng.

---

## 3. Definition of Done (DoD)

Một task chỉ được coi là hoàn thành khi đạt đủ:
1. Code/tài liệu tuân thủ `CODING_STANDARDS.md` (`G-D05`, không emoji, tiếng Việt có dấu cho docstring/comment logic Python) và giới hạn trong phạm vi đã duyệt.
2. Toàn bộ bài kiểm thử và cổng kiểm định liên quan (`scripts/verify.py`) chạy thực tế sau chỉnh sửa cuối cùng và trả exit code `0` (distinguish mandatory vs optional checks).
3. Không phát sinh secret, PII, absolute path máy cá nhân, format violation mới hoặc lỗi Ruff mới.
4. Hoàn tất **Documentation Synchronization Gate** dưới đây trong báo cáo hoàn thành.

---

## 4. Documentation Synchronization Gate (Bắt Buộc Mọi Task Completion Report)

Sau mỗi task hoàn thành, báo cáo kết quả bắt buộc phải liệt kê đầy đủ 8 hạng mục tác động sau. Nếu hạng mục nào không bị ảnh hưởng bởi thay đổi thực tế, ghi rõ `None` kèm lý do ngắn gọn — **không** sửa đổi tài liệu Markdown một cách hình thức khi tri thức không đổi:

1. **Implementation impact:** Tệp mã nguồn/test/config nào đã thay đổi hành vi.
2. **Architecture impact:** Có làm thay đổi luồng dữ liệu, ranh giới module hoặc thành phần hệ thống (`SYSTEM_OVERVIEW.md`) hay không.
3. **API contract impact:** Có thay đổi endpoint, method, auth, validation, status code hoặc JSON shape hay không.
4. **Security and privacy impact:** Có ảnh hưởng tới secrets, token, permission, RAG allowlist hoặc dữ liệu người dùng hay không.
5. **Testing impact:** Test/regression mới, lệnh chạy thực tế, exit code và kết quả coverage/artifact.
6. **Rules and skills impact:** Có cần cập nhật `.agents/rules/`, workflows hay chuyển/gỡ nhãn `stale` ở `.agents/skills/` hay không.
7. **Documentation impact:** Có cần cập nhật `docs/` hay `README.md` hay không (hoặc ghi `Documentation impact: None` cùng lý do).
8. **Decisions required:** Có phát sinh hoặc chạm tới quyết định `pending` (`D01`–`D11` hoặc quyết định mới) cần Project Owner phê duyệt hay không.
