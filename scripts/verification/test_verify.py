"""Bộ kiểm thử âm tính và hồi quy cho verification CLI, security scanner và format gate."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.verification.format_check import (  # noqa: E402
    check_emoji_in_file,
    check_python_file,
    count_docstring_words,
    run_format_check,
)
from scripts.verification.registry import CheckSpec  # noqa: E402
from scripts.verification.runner import (  # noqa: E402
    SCHEMA_VERSION,
    compute_aggregate_status,
    run_profile,
    write_result_artifact,
)
from scripts.verification.security_check import (  # noqa: E402
    redact_secrets,
    scan_hardcoded_secrets,
)


class VerifyRunnerNegativeTests(unittest.TestCase):
    """Kiểm thử các tình huống thất bại bắt buộc của canonical verification CLI."""

    def test_stdout_passed_with_nonzero_exit_still_fails(self):
        """Lệnh in chữ PASSED nhưng thoát mã 1 bắt buộc phải fail gate."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = {
                "fake-pass-fail": CheckSpec(
                    check_id="fake-pass-fail",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", "print('ALL CHECKS PASSED'); import sys; sys.exit(1)"]],
                )
            }
            payload, code = run_profile("fast", root, only_checks=["fake-pass-fail"], catalog=catalog)
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["checks"][0]["status"], "failed")
            self.assertEqual(payload["checks"][0]["exit_code"], 1)

    def test_missing_executable_reports_error_and_fails(self):
        """Lệnh không tồn tại phải trả status error và fail toàn gate."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = {
                "missing-cmd": CheckSpec(
                    check_id="missing-cmd",
                    required=True,
                    commands=lambda _r, _py: [["non_existent_binary_musictrack_12345"]],
                )
            }
            payload, code = run_profile("fast", root, only_checks=["missing-cmd"], catalog=catalog)
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["checks"][0]["status"], "error")

    def test_mandatory_check_skipped_fails_aggregate(self):
        """Check bắt buộc có trạng thái skipped/not_run không thể cho tổng trạng thái passed."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = {
                "skipped-required": CheckSpec(
                    check_id="skipped-required",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", "pass"]],
                    skip_if=lambda _r: "missing required service",
                )
            }
            payload, code = run_profile("fast", root, only_checks=["skipped-required"], catalog=catalog)
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["checks"][0]["status"], "not_run")

    def test_timeout_reports_timeout_and_fails(self):
        """Lệnh vượt quá timeout phải bị ngắt và trả về status timeout."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = {
                "slow-cmd": CheckSpec(
                    check_id="slow-cmd",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", "import time; time.sleep(2.0)"]],
                    timeout_seconds=0.1,
                )
            }
            payload, code = run_profile("fast", root, only_checks=["slow-cmd"], catalog=catalog)
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["checks"][0]["status"], "timeout")

    def test_missing_coverage_artifact_fails(self):
        """Lệnh thoát mã 0 nhưng thiếu file artifact kỳ vọng phải bị đánh dấu failed."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = {
                "no-artifact": CheckSpec(
                    check_id="no-artifact",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", "print('ok')"]],
                    expected_artifacts=("artifacts/coverage/missing.json",),
                )
            }
            payload, code = run_profile("fast", root, only_checks=["no-artifact"], catalog=catalog)
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "failed")
            self.assertIn("Missing or empty expected artifact", payload["checks"][0]["reason"])

    def test_secret_redaction_in_output_and_artifact(self):
        """Bí mật tổng hợp xuất hiện trong log hoặc payload phải bị che thành ***REDACTED***."""
        synth_ghp = '"' + "ghp_" + "A" * 36 + '"'
        synth_fernet = "FERNET_SECRET_KEY=" + '"' + "Z" * 44 + '"'
        raw = f"Authorization: Bearer abcdefgh12345678 token={synth_ghp} {synth_fernet}"
        cleaned = redact_secrets(raw)
        self.assertNotIn("A" * 20, cleaned)
        self.assertNotIn("Z" * 20, cleaned)
        self.assertNotIn("abcdefgh12345678", cleaned)
        self.assertIn("***REDACTED***", cleaned)

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "result.json"
            write_result_artifact({"schema_version": 1, "note": raw}, out_file)
            saved = out_file.read_text(encoding="utf-8")
            self.assertNotIn("A" * 20, saved)
            self.assertIn("***REDACTED***", saved)

    def test_working_directory_independence_and_unimplemented_profiles(self):
        """Gọi scripts/verify.py từ thư mục tạm vẫn phân giải đúng repo và profile chưa bật trả lỗi."""
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "verify.py"), "--profile", "integration", "--json"],
                cwd=tmp,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertNotEqual(proc.returncode, 0)
            data = json.loads(proc.stdout)
            self.assertEqual(data["schema_version"], SCHEMA_VERSION)
            self.assertEqual(data["status"], "not_run")

    def test_structured_result_consistency_and_unknown_id(self):
        """Unknown check ID hoặc check ID trùng lặp bị từ chối rõ ràng với exit code khác 0."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload, code = run_profile("fast", root, only_checks=["does-not-exist"])
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "error")

            status_dup = compute_aggregate_status(
                [{"id": "a", "required": True, "status": "passed"}, {"id": "a", "required": True, "status": "passed"}],
                ["a"],
            )
            self.assertEqual(status_dup, "error")

    def test_failure_diagnostic_log_preserves_full_output_and_keeps_tail(self):
        """Lỗi vượt quá 600 ký tự vẫn giữ đủ full log theo run_id/check_id trong diagnostic_log."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = "print('HEADER_MARKER_' + 'X' * 2200 + '_TAIL_MARKER')"
            catalog = {
                "long-fail": CheckSpec(
                    check_id="long-fail",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", script + "; import sys; sys.exit(1)"]],
                )
            }
            payload, code = run_profile("fast", root, only_checks=["long-fail"], catalog=catalog)
            self.assertNotEqual(code, 0)
            chk = payload["checks"][0]
            self.assertEqual(chk["status"], "failed")
            self.assertLessEqual(len(chk["output_tail"]), 600)
            self.assertIn("_TAIL_MARKER", chk["output_tail"])
            self.assertNotIn("HEADER_MARKER_", chk["output_tail"])

            diag_rel = chk.get("diagnostic_log", "")
            self.assertTrue(diag_rel.startswith(f"artifacts/verify/logs/{payload['run_id']}/long-fail.log"))
            full_text = (root / diag_rel).read_text(encoding="utf-8")
            self.assertIn("HEADER_MARKER_", full_text)
            self.assertIn("_TAIL_MARKER", full_text)

    def test_diagnostic_log_redacts_secrets_on_disk(self):
        """Nhật ký chẩn đoán ghi ra đĩa khi check thất bại phải che toàn bộ bí mật."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            synth_ghp = "ghp_" + ("B" * 36)
            synth_fernet = "FERNET_SECRET_KEY=" + '"' + ("Q" * 44) + '"'
            emit_cmd = (
                "import sys; "
                f"print('Authorization: Bearer secret_bearer_9999 {synth_ghp}'); "
                f"print({synth_fernet!r}, file=sys.stderr); "
                "sys.exit(1)"
            )
            catalog = {
                "leak-fail": CheckSpec(
                    check_id="leak-fail",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", emit_cmd]],
                )
            }
            payload, code = run_profile("fast", root, only_checks=["leak-fail"], catalog=catalog)
            self.assertNotEqual(code, 0)
            chk = payload["checks"][0]
            self.assertNotIn("B" * 20, chk["output_tail"])
            self.assertNotIn("Q" * 20, chk["output_tail"])
            self.assertNotIn("secret_bearer_9999", chk["output_tail"])
            self.assertIn("***REDACTED***", chk["output_tail"])

            diag_text = (root / chk["diagnostic_log"]).read_text(encoding="utf-8")
            self.assertNotIn("B" * 20, diag_text)
            self.assertNotIn("Q" * 20, diag_text)
            self.assertNotIn("secret_bearer_9999", diag_text)
            self.assertIn("***REDACTED***", diag_text)

    def test_redaction_before_truncation_at_600_char_boundary(self):
        """Bí mật nằm giao ranh giới 600 ký tự phải bị che trên JSON, console và log."""
        import contextlib
        import io
        from unittest.mock import patch

        synth_ghp = "ghp_" + ("M" * 40)
        trailing = "P" * 570
        # Tổng dài >600 sao cho phần 'ghp_' nằm ngoài 600 ký tự cuối nếu cắt trước khi che
        fail_script = f"import sys; print('PREFIX_' + {synth_ghp!r} + ' ' + {trailing!r}); sys.exit(1)"
        timeout_script = (
            f"import sys, time; print('TIMEOUT_' + {synth_ghp!r} + ' ' + {trailing!r}, flush=True); time.sleep(2.0)"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = {
                "boundary-fail": CheckSpec(
                    check_id="boundary-fail",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", fail_script]],
                ),
                "boundary-timeout": CheckSpec(
                    check_id="boundary-timeout",
                    required=True,
                    timeout_seconds=0.3,
                    commands=lambda _r, py: [[str(py), "-c", timeout_script]],
                ),
            }
            payload, code = run_profile(
                "fast",
                root,
                only_checks=["boundary-fail", "boundary-timeout"],
                catalog=catalog,
            )
            self.assertNotEqual(code, 0)

            out_json = root / "result.json"
            write_result_artifact(payload, out_json)
            saved_json = out_json.read_text(encoding="utf-8")
            self.assertNotIn("M" * 10, saved_json)

            for chk in payload["checks"]:
                self.assertNotIn("M" * 10, chk["output_tail"])
                self.assertIn("***REDACTED***", chk["output_tail"])
                diag_text = (root / chk["diagnostic_log"]).read_text(encoding="utf-8")
                self.assertNotIn("M" * 10, diag_text)
                self.assertIn("***REDACTED***", diag_text)

            # Kiểm tra console output của verify CLI cũng không rò rỉ mảnh bí mật
            import scripts.verify as verify_cli

            buf = io.StringIO()
            with patch("scripts.verify.run_profile", return_value=(payload, code)), contextlib.redirect_stdout(buf):
                ret = verify_cli.main(["--profile", "fast"])
            console_out = buf.getvalue()
            self.assertNotEqual(ret, 0)
            self.assertNotIn("M" * 10, console_out)
            self.assertIn("***REDACTED***", console_out)

    def test_stale_artifact_from_previous_run_fails_and_preserves_siblings(self):
        """Artifact cũ còn sót lại phải bị xóa trước khi chạy; exit 0 không tạo mới sẽ fail."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cov_dir = root / "artifacts" / "coverage"
            cov_dir.mkdir(parents=True, exist_ok=True)
            stale_file = cov_dir / "stale.json"
            stale_file.write_text('{"stale": true}', encoding="utf-8")
            sibling_file = cov_dir / "keep_me.txt"
            sibling_file.write_text("unrelated", encoding="utf-8")

            catalog = {
                "no-new-artifact": CheckSpec(
                    check_id="no-new-artifact",
                    required=True,
                    commands=lambda _r, py: [[str(py), "-c", "print('done')"]],
                    expected_artifacts=("artifacts/coverage/stale.json",),
                )
            }
            payload, code = run_profile("fast", root, only_checks=["no-new-artifact"], catalog=catalog)
            self.assertNotEqual(code, 0)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["checks"][0]["status"], "failed")
            self.assertIn("Missing or empty expected artifact", payload["checks"][0]["reason"])
            self.assertFalse(stale_file.exists())
            self.assertTrue(sibling_file.is_file())
            self.assertEqual(sibling_file.read_text(encoding="utf-8"), "unrelated")

    def test_aggregate_status_rejects_missing_and_unknown_required_status(self):
        """Mandatory check chỉ được chấp nhận khi status chính xác là passed."""
        self.assertEqual(
            compute_aggregate_status([{"id": "req", "required": True}], ["req"]),
            "failed",
        )
        self.assertEqual(
            compute_aggregate_status([{"id": "req", "required": True, "status": None}], ["req"]),
            "failed",
        )
        self.assertEqual(
            compute_aggregate_status([{"id": "req", "required": True, "status": "warning"}], ["req"]),
            "failed",
        )
        self.assertEqual(
            compute_aggregate_status([{"id": "req", "required": True, "status": "PASSED"}], ["req"]),
            "failed",
        )
        self.assertEqual(
            compute_aggregate_status([{"id": "req", "required": True, "status": "passed"}], ["req"]),
            "passed",
        )


class FormatAndSecurityValidatorTests(unittest.TestCase):
    """Kiểm thử validator G-D05 (AST/tokenize/Unicode emoji) và quét bảo mật."""

    def test_docstring_word_count_boundaries_and_ast_cases(self):
        """Kiểm tra ranh giới 79/80/81 từ, multiline, async, method, nested và thiếu docstring."""
        w79 = " ".join(["từ"] * 79)
        w80 = " ".join(["từ"] * 80)
        w81 = " ".join(["từ"] * 81)
        self.assertEqual(count_docstring_words(f"\n    {w79}\n    "), 79)
        self.assertEqual(count_docstring_words(w80), 80)
        self.assertEqual(count_docstring_words(w81), 81)

        sample_code = (
            f"def ok_79():\n    \"\"\"{w79}\"\"\"\n    pass\n\n"
            f"def ok_80():\n    \"\"\"\n    {w80}\n    \"\"\"\n    pass\n\n"
            f"async def bad_81():\n    \"\"\"{w81}\"\"\"\n    pass\n\n"
            f"class Demo:\n"
            f"    def missing_doc(self):\n"
            f"        def inner_missing():\n"
            f"            return 1\n"
            f"        return inner_missing()\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            fpath = Path(tmp) / "sample.py"
            fpath.write_text(sample_code, encoding="utf-8")
            violations, _ = check_python_file(fpath, "sample.py")
            rule_symbols = {(v["rule_id"], v["symbol"]) for v in violations}
            self.assertIn(("PY-DOC-002", "bad_81"), rule_symbols)
            self.assertIn(("PY-DOC-001", "Demo.missing_doc"), rule_symbols)
            self.assertIn(("PY-DOC-001", "Demo.missing_doc.inner_missing"), rule_symbols)
            self.assertNotIn(("PY-DOC-002", "ok_79"), rule_symbols)
            self.assertNotIn(("PY-DOC-002", "ok_80"), rule_symbols)

    def test_emoji_unicode_detection_preserves_vietnamese_and_blocks_new_violation(self):
        """Phát hiện emoji bằng escape Unicode nhưng giữ nguyên tiếng Việt có dấu và chặn vi phạm mới."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            clean_file = root / "scripts" / "clean.py"
            clean_file.write_text(
                'def ham_hop_le():\n    """Hàm chuẩn hóa dữ liệu tiếng Việt có dấu."""\n    return "Đặng Văn Ân [PASSED]"\n',
                encoding="utf-8",
            )
            self.assertEqual(check_emoji_in_file(clean_file, "scripts/clean.py"), [])

            # Ghi baseline sạch ban đầu
            baseline_file = root / "baseline.json"
            res_ok = run_format_check(repo_root=root, mode="transition", baseline_path=baseline_file, write_baseline=True)
            self.assertTrue(res_ok["passed"])

            # Chèn emoji qua Unicode escape để kiểm tra detector (không chèn literal vào source test)
            dirty_file = root / "scripts" / "dirty.py"
            emoji_char = chr(0x1F600)
            flag_seq = chr(0x1F1FB) + chr(0x1F1F3)
            dirty_file.write_text(
                f'def bad():\n    """Mô tả {emoji_char} {flag_seq}."""\n    return 1\n',
                encoding="utf-8",
            )
            hits = check_emoji_in_file(dirty_file, "scripts/dirty.py")
            self.assertGreaterEqual(len(hits), 1)
            res_fail = run_format_check(repo_root=root, mode="transition", baseline_path=baseline_file)
            self.assertFalse(res_fail["passed"])
            self.assertGreaterEqual(res_fail["new_violations_count"], 1)

    def test_hardcoded_secret_scanner_detects_synthetic_fixture(self):
        """Bộ quét bí mật phát hiện fixture giả lập ở code, docs và .agents mà không lộ giá trị."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_py = root / "leak.py"
            synth_secret = "FERNET_SECRET_KEY=" + '"' + ("K" * 44) + '"'
            bad_py.write_text(synth_secret + "\n", encoding="utf-8")

            docs_md = root / "docs" / "leak.md"
            docs_md.parent.mkdir(parents=True, exist_ok=True)
            synth_ghp = "ghp_" + ("N" * 36)
            docs_md.write_text(f"Token sample: {synth_ghp}\n", encoding="utf-8")

            agents_md = root / ".agents" / "leak.md"
            agents_md.parent.mkdir(parents=True, exist_ok=True)
            synth_gsk = "gsk_" + ("P" * 36)
            agents_md.write_text(f"Provider key: {synth_gsk}\n", encoding="utf-8")

            res = scan_hardcoded_secrets(root)
            self.assertFalse(res["passed"])
            finding_paths = {f["path"] for f in res["findings"]}
            self.assertIn("leak.py", finding_paths)
            self.assertIn("docs/leak.md", finding_paths)
            self.assertIn(".agents/leak.md", finding_paths)
            serialized = json.dumps(res)
            self.assertNotIn("K" * 20, serialized)
            self.assertNotIn("N" * 20, serialized)
            self.assertNotIn("P" * 20, serialized)

    def test_format_check_detects_emoji_in_docs_and_agents_markdown(self):
        """Kiểm tra format gate phát hiện emoji mới trong docs/ và .agents/ khi chạy transition."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / ".agents").mkdir()
            (root / "docs" / "ok.md").write_text("# Sạch sẽ\n\nTiếng Việt có dấu.\n", encoding="utf-8")
            baseline_file = root / "baseline.json"
            ok_res = run_format_check(
                repo_root=root,
                mode="transition",
                baseline_path=baseline_file,
                write_baseline=True,
            )
            self.assertTrue(ok_res["passed"])

            emoji_char = chr(0x1F680)
            (root / ".agents" / "bad.md").write_text(f"# Agent {emoji_char}\n", encoding="utf-8")
            fail_res = run_format_check(
                repo_root=root,
                mode="transition",
                baseline_path=baseline_file,
            )
            self.assertFalse(fail_res["passed"])
            self.assertGreaterEqual(fail_res["new_violations_count"], 1)


if __name__ == "__main__":
    unittest.main()
