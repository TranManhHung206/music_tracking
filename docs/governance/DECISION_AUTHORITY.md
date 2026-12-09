# Decision Authority & Instruction Hierarchy

- **Doc ID:** `GOV-AUT`
- **Trạng thái:** `active`
- **Chủ sở hữu:** Project Owner

---

## 1. Thứ Bậc Chỉ Thị (`Instruction Hierarchy` — 5 Tầng)

Khi tài liệu hoặc chỉ thị có xung đột, áp dụng đúng thứ bậc ưu tiên dưới đây (không dùng thời điểm sửa file gần nhất để tự ghi đè):

1. **Tầng 1 — Platform & Sandbox Safety:** An toàn nền tảng, quyền công cụ và giới hạn sandbox hệ thống luôn có hiệu lực cao nhất.
2. **Tầng 2 — Project Owner Directives & Approved Decisions:** Chỉ thị hiện hành của Project Owner trong phạm vi hợp lệ và các quyết định đã phê duyệt ([DECISION_REGISTER.md](DECISION_REGISTER.md)).
3. **Tầng 3 — Canonical Governance & Security Policies:** Các chuẩn mực `active` trong `docs/governance/` và `docs/standards/` (bao gồm `SECURITY_AND_PRIVACY.md`).
4. **Tầng 4 — Active Task Plan & Domain Standards:** Kế hoạch triển khai được duyệt, tiêu chí nghiệm thu của milestone hiện tại, ADR đã duyệt và quy tắc theo miền (không được vượt quyền Tầng 3).
5. **Tầng 5 — Workflows, Skills, Runbooks & Examples:** Hướng dẫn thao tác và ví dụ. Tài liệu lịch sử (`owner-local reference`) chỉ dùng làm bằng chứng đối soát, không có quyền ghi đè quy tắc `active`.

---

## 2. Ma Trận Quyền Hạn (`Project Owner` vs `Coding Agent`)

| Nhóm hành động | Quyền của Coding Agent | Điều kiện bắt buộc |
| :--- | :--- | :--- |
| Đọc mã nguồn, chạy kiểm thử offline (`scripts/verify.py`), tra cứu tài liệu chuẩn | **Được tự thực hiện** | Tuân thủ isolation và zero-leakage; không lộ bí mật vào output. |
| Sửa lỗi nhỏ trong phạm vi ticket đã giao, bổ sung regression test cùng scope | **Được tự thực hiện** (trong phạm vi được giao) | Tuân thủ `G-D05`, không đổi API contract, không sửa business logic ngoài phạm vi. |
| Thay đổi tính năng mới, UX/UI, API contract, DB schema/migration, prompt/tool/RAG corpus, cấu hình phụ thuộc/CI | **Bắt buộc Plan-First & Owner Approval** | Trình bày kế hoạch trong chat (kèm affected files, rủi ro, tiêu chí nghiệm thu) và dừng chờ duyệt trước khi sửa mã. |
| Phê duyệt quyết định mở (`D01`–`D11`), nới lỏng gate kiểm định, thay đổi decision đã chốt (`G-D01`–`G-D07`) | **Cấm tự ý quyết định** | Chỉ được ghi trạng thái `Pending` hoặc đề xuất phương án để Project Owner chọn. |
| Thao tác Git thay đổi lịch sử/remote (`git commit`, `push`, `merge`, `reset --hard`, `clean -fdx`, `push --force`), xóa/ghi đè thay đổi của Owner | **Cấm tự ý thực hiện** | Chỉ chuẩn bị diff và đề xuất lệnh Git; thực thi khi Owner yêu cầu hoặc tự chạy. |
| Gọi LLM trả phí ngoài live eval, đọc/in giá trị `.env` thật, xóa model cache hoặc DB cục bộ của Owner | **Cấm tuyệt đối** | Dùng fixtures giả lập (`G-D07`) và môi trường cô lập (`config.settings_test`, `:memory:`). |
