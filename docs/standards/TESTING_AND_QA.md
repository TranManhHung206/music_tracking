# Testing & Quality Assurance Standards

- **Doc ID:** `STD-QA`
- **Trạng thái:** `active`
- **Cổng kiểm định duy nhất (`canonical entry point`):** `scripts/verify.py` (`G-D02`)

---

## 1. Chiến Lược Kiểm Thử & Cô Lập Ngoại Tuyến (`G-D07`)

1. **Mặc định Deterministic Offline (`--profile deterministic`):**
   - Toàn bộ bài kiểm thử unit/API/verification chuẩn phải chạy được không cần kết nối mạng, không gọi Spotify Web API thật và không cần LLM API key trả phí.
   - Backend chạy qua `--settings=config.settings_test` với `IsolatedDiscoverRunner` ([../../backend/config/test_runner.py](../../backend/config/test_runner.py)): bật fail-closed `NetworkGuard` (chặn `socket.connect`, `connect_ex`, `create_connection`, `getaddrinfo`, kể cả loopback trừ `TEST_ALLOWED_HOSTS`) và `BackgroundThreadLifecycleGuard` (đồng bộ thread nền trước khi kiểm network + hậu kiểm cuối suite).
   - Codebase RAG tests sử dụng `DeterministicTestEmbeddingFunction` trong [rag_test_isolation.py](../../backend/config/rag_test_isolation.py), Chroma in-memory hoặc persistent store tạm với dữ liệu giả. Runner cài fixture ở cấp suite/class và từng test, inject store trước constructor dịch vụ, reset RAG/Assistant singletons, đóng clients trước khi cleanup; BM25 constructor/I/O và Chroma persistent factory từ chối đường dẫn ngoài fixture. Vi phạm bị bắt trong code vẫn làm đỏ hậu kiểm. Đây là kiểm soát biên Python cho test, không phải filesystem sandbox cấp hệ điều hành.
   - Unexpected violations của nested fixture được chuyển lên parent và tiêu thụ khi hậu kiểm để không mất finding hoặc đếm lặp. Mọi registered client đều được thử đóng; lỗi body/enter và cleanup được giữ bằng exception group, patches/active state vẫn được restore. Method/suite teardown errors làm result thất bại. Runner đồng bộ tracked threads khi suite RAG guard còn hiệu lực, rồi hậu kiểm lỗi trễ sau teardown; bounded timeout là failure, không bảo đảm containment của arbitrary surviving threads.
   - `settings_test` mock `dotenv.load_dotenv` khi import settings chung và chặn `DotEnv.dict` trong lúc nạp trước Chroma (SDK có import-time `Settings()` đọc cwd `.env`). Client factories trong fixture cấp settings `_env_file=None`; không cần Owner tự đặt `PYTHON_DOTENV_DISABLED`. Không chạy kiểm thử bằng settings production hoặc đọc nội dung DB/RAG/credentials thật. Regression dùng forbidden-owner-path fixtures giả, không dùng đường dẫn Owner thật làm negative control.
   - Assurance hiện tại chỉ cho canonical execution serial (không `--parallel`). Fresh-process probes kiểm Django/Celery initialization, test discovery, fixture transitive imports và captured/native constructor aliases trên canaries giả; không phải native integration proof hoặc bảo đảm an toàn cho mọi import/parallel mode tùy ý.
2. **Phân biệt Profiles của `scripts/verify.py`:**
   - `fast`: Kiểm tra nhanh tĩnh/biên dịch (`env-template-check`, `django-check`, `frontend-lint`, `frontend-typecheck`, `security-static-audit`, `format-gate`, `verify-tooling-tests`).
   - `deterministic`: Cổng bắt buộc cho mọi PR/CI (`12` required checks gồm Django check/migrations, Backend tests + coverage, Frontend lint/typecheck/node tests/vitest coverage/build, security static audit, format gate, verify tooling tests; và `2` optional checks: `ruff-baseline`, `agent-harness-tests` tự skip hợp lệ trên clean checkout thiếu `.agents/`).
   - `integration` và `ai-eval`: Hiện chưa kích hoạt, trả mã thoát `2` (`status: "not_run"`), **cấm** trả `PASS` giả; triển khai ở `M3`/`M5`/`M6`.

---

## 2. Phân Biệt Bằng Chứng Kiểm Thử (`Static` vs `Runtime`)

| Nhóm kiểm tra | Giá trị thực tế | Giới hạn không được suy diễn |
| :--- | :--- | :--- |
| Script kiểm tra tĩnh (`.agents/skills/*/scripts/verify_*.py`, `security_check.py`) | Rà soát cấu hình, schema tĩnh, URL permissions, mẫu XSS/SQLi, AST/emoji. | **Không** thay thế runtime authorization tests (`M3`), runtime component tests (`M4`) hay browser E2E (`M5`). |
| Frontend `npm test` (`49` Node tests) | `27` runtime behavior assertions + `22` static source-string assertions. | Nhóm static sẽ chuyển dần sang behavior tests (`M4-S3.6`). |
| Frontend `npm run test:coverage` (Vitest v8) | Đo toàn bộ `43` tệp `frontend/src/**/*.{ts,tsx}` làm mẫu số. | Hiện mới có smoke tests (`2.79%` lines); **không** cộng gộp Node tests vào % Vitest khi chưa hợp nhất dữ liệu. |
| Backend `coverage.py` (`pyproject.toml`) | Đo line + branch coverage trên `92` tệp thuộc 5 app (`74.08%` combined / `62.28%` branch tại mốc M1). | Không áp đặt ngưỡng % tùy ý khi chưa chốt coverage baseline mục tiêu; luôn xóa expected artifact cũ trước khi chạy (`F02`). |

---

## 3. Quy Tắc Kết Luận & Chống Gian Lận Gate

- **Fail-closed:** Mandatory check chỉ được tính đạt khi `status == "passed"` chính xác (`F03`); mọi trạng thái `failed`, `timeout`, `error`, `skipped`, `not_run` hoặc thiếu artifact đều làm toàn bộ cổng `failed`.
- **Fail-before / Pass-after:** Khi sửa bug, ưu tiên viết regression test tái hiện lỗi trước khi vá; **cấm** xóa test hoặc nới lỏng assertion để ép xanh.
- **Vệ sinh log & artifact:** `scripts/verification/runner.py` luôn che giấu bí mật (`redact_secrets`) trước khi cắt tail 600 ký tự và trước khi ghi full log vào `artifacts/verify/logs/<run_id>/`.
- **Chi tiết tooling không tính là test nghiệp vụ sản phẩm:** Test hạ tầng (`tests_infra.py`, `test_verify.py`, `.agents/harness/test_harness.py`) chứng minh công cụ hoạt động đúng, không thay thế kiểm thử chức năng ứng dụng.
