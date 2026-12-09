# Git & Release Standards

- **Doc ID:** `STD-GIT`
- **Trạng thái:** `active`

---

## 1. Quy Chuẩn Nhánh (`Branching`)

- `main`: Nhánh ổn định, chứa mã nguồn và tài liệu đã vượt qua deterministic verification và được Project Owner review/merge qua PR.
- `development`: Nhánh tích hợp tính năng sản phẩm (theo thực tế repository hiện hữu).
- Nhánh công việc tách từ `main` hoặc `development` tùy phạm vi đã duyệt (ví dụ `feat/*`, `fix/*`, `docs/*`, `governance/*`, `refactor/*`).

---

## 2. Quy Chuẩn Commit & Pull Request

- **Conventional Commits (cấm emoji):** `<type>(<scope tùy chọn>): <mô tả ngắn gọn tiếng Anh hoặc tiếng Việt có dấu rõ ràng>`
  - `<type>` hợp lệ: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `ci`.
- **Stage có kiểm soát (`Curated Staging`):**
  - Cấm dùng `git add -A` hoặc `git add .` một cách mù quáng khi working tree có file cá nhân/cấu hình cục bộ.
  - Kiểm tra `git status --short`, `git diff --cached --stat`, `git diff --cached --check`, và `git check-ignore` trước khi commit.
  - Tuyệt đối không đưa `.env`, `db.sqlite3*`, `owner_md/`, `.vscode/`, `artifacts/`, hoặc kết quả quét có chứa dữ liệu nhạy cảm lên commit.
- **Quy tắc An Toàn Tuyệt Đối:**
  - Coding Agent **không** tự `git commit`, `git push`, `git merge`, `git reset --hard`, `git clean -fdx`, `git stash` làm mất thay đổi của Owner, hay `git push --force`.
  - Mọi thao tác đẩy nhánh/merge/release do Project Owner kiểm tra và phê duyệt hoặc tự thực thi.

---

## 3. Chính Sách Release & Rollback

1. **Điều kiện trước khi xem xét Release (`M6` trở đi):**
   - Vượt qua toàn bộ cổng `scripts/verify.py --profile deterministic`, hosted CI trên `main`, các cổng `integration` / `eval` theo phạm vi phát hành, và được Project Owner phê duyệt quyết định release riêng.
2. **Rollback an toàn:**
   - Ưu tiên tạo commit `git revert` trên nhánh mới hoặc PR đảo ngược thay đổi thay vì viết lại lịch sử (`rebase`/`force-push`) trên nhánh chia sẻ `main`.
   - Khi rollback liên quan đến schema migration hoặc dữ liệu, phải kiểm tra tác động ngược trước khi thực hiện và báo cáo đầy đủ bằng chứng cho Project Owner.
