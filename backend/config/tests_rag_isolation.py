"""Regression cho RAG factories, singleton, store tạm và việc nạp dotenv."""

import io
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from config.rag_test_isolation import (
    DeterministicTestEmbeddingFunction,
    RAGTestIsolation,
    UnexpectedRAGPathError,
    get_active_rag_isolation,
)


class RAGIsolationRegressionTests(SimpleTestCase):
    """Kiểm chứng I/O thật trên dữ liệu giả cùng negative controls không chạm Owner."""

    def _chunk(self):
        """Tạo duy nhất một tài liệu giả không chứa nội dung Spotify thật."""
        from ai_engine.services.rag.schemas import ChunkMetadata, CodeChunk

        return CodeChunk(
            text="Synthetic fixture about safe storage and retrieval",
            metadata=ChunkMetadata(
                doc_id="synthetic", chunk_id="synthetic:0", path="backend/sample.py",
                source_type="code", line_start=1, line_end=2,
            ),
        )

    def test_default_factories_inject_stores_before_constructor(self):
        """Mọi alias factory dùng store thật cô lập trước khi constructor dịch vụ chạy."""
        from ai_engine import views
        from ai_engine.services.assistant import website_support
        from ai_engine.services.rag.service import get_rag_service

        guard = get_active_rag_isolation()
        self.assertIsNotNone(guard)
        with patch("chromadb.PersistentClient", side_effect=AssertionError("forbidden synthetic path")) as persistent:
            service = get_rag_service()
            self.assertIs(service, views.get_rag_service())
            self.assertIs(service, website_support.get_rag_service())
        persistent.assert_not_called()
        self.assertIsInstance(service.chroma_store.embedding_fn, DeterministicTestEmbeddingFunction)
        self.assertEqual(service.chroma_store.count(), 0)
        self.assertTrue(service.bm25_store.persist_path.is_relative_to(guard.root))
        self.assertFalse(service.bm25_store.persist_path.exists())

    def test_singletons_and_temporary_resources_have_scoped_lifecycle(self):
        """Fixture mới không kế thừa index hoặc singleton của fixture trước và dọn tài nguyên."""
        from ai_engine.services.rag.service import get_rag_service
        from ai_engine.services.assistant.service import get_assistant_service

        outer_service = get_rag_service()
        outer_assistant = get_assistant_service()
        for _ in range(2):
            with RAGTestIsolation() as inner:
                service = get_rag_service()
                self.assertIsNot(service, outer_service)
                self.assertIsNot(get_assistant_service(), outer_assistant)
                self.assertEqual(service.chroma_store.count(), 0)
                service.chroma_store.upsert_chunks([self._chunk()])
                service.bm25_store.upsert_chunks([self._chunk()])
                service.bm25_store.persist()
                root = inner.root
                self.assertTrue(service.bm25_store.persist_path.exists())
            self.assertFalse(root.exists())
            self.assertTrue(all(client._closed for client in inner.clients))
            self.assertIs(get_rag_service(), outer_service)
            self.assertIs(get_assistant_service(), outer_assistant)

    def test_forbidden_synthetic_paths_rejected_before_constructors(self):
        """Chặn đường dẫn Owner giả trước primitive Chroma và constructor BM25."""
        import chromadb
        from ai_engine.services.rag.vectorstore.bm25_store import BM25Store

        guard = get_active_rag_isolation()
        with TemporaryDirectory() as fake_owner:
            canary = Path(fake_owner) / "bm25.pkl"
            canary.write_bytes(b"synthetic untouched canary")
            with guard.expect_forbidden_path(), patch("config.rag_test_isolation._PERSISTENT_CLIENT") as primitive:
                with self.assertRaises(UnexpectedRAGPathError):
                    chromadb.PersistentClient(path=fake_owner)
                with self.assertRaises(UnexpectedRAGPathError):
                    BM25Store(persist_path=canary)
            primitive.assert_not_called()
            self.assertEqual(canary.read_bytes(), b"synthetic untouched canary")

    def test_bm25_late_path_mutation_cannot_read_write_or_delete(self):
        """Dù persist_path bị thay sau constructor, BM25 vẫn bị chặn trước mọi I/O."""
        from ai_engine.services.rag.vectorstore.bm25_store import BM25Store

        guard = get_active_rag_isolation()
        store = BM25Store()
        with TemporaryDirectory() as fake_owner:
            canary = Path(fake_owner) / "bm25.pkl"
            canary.write_bytes(b"synthetic untouched canary")
            store.persist_path = canary
            for method in (store.load, store.persist, store.clear):
                with guard.expect_forbidden_path(), self.assertRaises(UnexpectedRAGPathError):
                    method()
            self.assertEqual(canary.read_bytes(), b"synthetic untouched canary")

    def test_temporary_persistent_chroma_and_bm25_roundtrip(self):
        """Giữ kiểm thử storage thật trên thư mục tạm với embedding và dữ liệu giả."""
        from ai_engine.services.rag.vectorstore.bm25_store import BM25Store
        from ai_engine.services.rag.vectorstore.chroma_store import ChromaStore

        guard = get_active_rag_isolation()
        chroma = ChromaStore(persist_dir=str(guard.root / "persistent"),
                             embedding_function=DeterministicTestEmbeddingFunction())
        chroma.upsert_chunks([self._chunk()])
        self.assertEqual(chroma.count(), 1)
        self.assertEqual(len(chroma.search_dense("synthetic storage", top_k=1)), 1)
        bm25 = BM25Store()
        bm25.upsert_chunks([self._chunk()])
        bm25.persist()
        restored = BM25Store()
        self.assertTrue(restored.load())
        self.assertEqual(restored.count(), 1)
        self.assertEqual(len(restored.search_sparse("storage", top_k=1)), 1)
        restored.clear()
        self.assertFalse(restored.persist_path.exists())

    def test_factory_embeddings_do_not_download_external_models(self):
        """Positive retrieval không gọi nhánh tải model ONNX hay dịch vụ ngoài."""
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
        from ai_engine.services.rag.service import get_rag_service

        with patch.object(ONNXMiniLM_L6_V2, "_download_model_if_not_exists", side_effect=AssertionError("download forbidden")) as download:
            service = get_rag_service()
            service.chroma_store.upsert_chunks([self._chunk()])
            self.assertEqual(len(service.chroma_store.search_dense("synthetic storage", top_k=1)), 1)
        download.assert_not_called()

    def test_caught_path_violation_fails_result_audit(self):
        """Ngoại lệ bị code bắt vẫn làm đỏ hậu kiểm, không tạo false-green."""
        from config.test_runner import IsolatedTestResult

        result = IsolatedTestResult(unittest.runner._WritelnDecorator(io.StringIO()),
                                    descriptions=False, verbosity=0,
                                    thread_guard=SimpleNamespace(collect_failures=lambda: ([], [])))
        result._rag_guard = SimpleNamespace(violations=["synthetic denied access"])
        result._audit_post_test(self)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("RAG", result.failures[0][1])

    def test_settings_skip_dotenv_without_manual_environment_flag(self):
        """Process mới không đọc dotenv; thư viện vẫn đọc được fixture giả sau import."""
        backend = Path(__file__).resolve().parents[1]
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "PATH", "TEMP", "TMP", "USERPROFILE") if key in os.environ}
        env["PYTHONPATH"] = str(backend)
        code = (
            "from unittest.mock import patch\n"
            "from pathlib import Path\n"
            "from tempfile import TemporaryDirectory\n"
            "with patch('dotenv.main.DotEnv.dict', side_effect=AssertionError('dotenv read forbidden')):\n"
            " import config.settings_test as settings\n"
            " assert settings.DATABASES['default']['NAME'] == ':memory:'\n"
            "from dotenv import dotenv_values\n"
            "with TemporaryDirectory() as tmp:\n"
            " path = Path(tmp) / 'synthetic.env'\n"
            " path.write_text('SYNTHETIC_PROBE=fixture', encoding='utf-8')\n"
            " assert dotenv_values(path)['SYNTHETIC_PROBE'] == 'fixture'\n"
        )
        result = subprocess.run([sys.executable, "-c", code], cwd=backend, env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)


class RAGClassFixtureIsolationTests(SimpleTestCase):
    """Bảo vệ cả setUpClass trước khi unittest gọi startTest của từng method."""

    @classmethod
    def setUpClass(cls):
        """Khởi tạo service ở cấp class bên trong fixture suite đã cô lập."""
        super().setUpClass()
        from ai_engine.services.rag.service import get_rag_service

        cls.class_guard = get_active_rag_isolation()
        cls.class_service = get_rag_service()

    def test_class_and_method_factories_are_isolated(self):
        """Factory của method không tái sử dụng singleton hoặc thư mục store của class."""
        from ai_engine.services.rag.service import get_rag_service

        method_guard = get_active_rag_isolation()
        self.assertIsNotNone(self.class_guard)
        self.assertNotEqual(self.class_guard.root, method_guard.root)
        self.assertIsNot(self.class_service, get_rag_service())
        self.assertTrue(self.class_service.bm25_store.persist_path.is_relative_to(self.class_guard.root))


class RAGIndependentReviewCorrectionTests(SimpleTestCase):
    """Regression cho accounting lồng nhau và failure paths của teardown."""

    def _result(self):
        """Tạo result độc lập để kiểm chứng fail-safe mà không làm nhiễu suite ngoài."""
        from config.test_runner import IsolatedTestResult

        return IsolatedTestResult(unittest.runner._WritelnDecorator(io.StringIO()),
                                  descriptions=False, verbosity=0,
                                  thread_guard=SimpleNamespace(collect_failures=lambda: ([], [])))

    def test_caught_nested_violation_fails_parent_result(self):
        """Violation bị bắt trong fixture con vẫn làm result của parent thất bại."""
        with RAGTestIsolation() as parent:
            with RAGTestIsolation() as child:
                try:
                    child.check_path(parent.root / "synthetic_forbidden")
                except UnexpectedRAGPathError:
                    pass
            self.assertEqual(len(parent.violations), 1)
            result = self._result()
            result._rag_guard = parent
            result._audit_post_test(self)
            self.assertFalse(result.wasSuccessful())
            self.assertEqual(len(result.failures), 1)
            self.assertEqual(parent.violations, [])

    def test_expected_nested_controls_do_not_propagate_failures(self):
        """Negative control chủ đích không trở thành unexpected violation ở parent."""
        with RAGTestIsolation() as parent:
            with RAGTestIsolation() as child:
                with child.expect_forbidden_path(), self.assertRaises(UnexpectedRAGPathError):
                    child.check_path(parent.root / "synthetic_forbidden")
            self.assertEqual(child.violations, [])
            self.assertEqual(parent.violations, [])

    def test_cleanup_attempts_all_clients_and_preserves_all_errors(self):
        """Mọi client được thử đóng, patches được restore, lỗi gốc và cleanup đều được giữ."""
        import chromadb
        from ai_engine.services.rag import config, service

        previous = get_active_rag_isolation()
        previous_config, previous_service = config._config_instance, service._service_singleton
        previous_factory = chromadb.PersistentClient
        events = []
        original = ValueError("synthetic body failure")

        class FakeClient:
            """Client giả ghi nhận thứ tự đóng và lỗi có chủ đích."""

            def __init__(self, name, fail=False):
                """Lưu nhãn giả và trạng thái lỗi."""
                self.name, self.fail = name, fail

            def close(self):
                """Ghi lượt đóng và có thể phát lỗi giả."""
                events.append(self.name)
                if self.fail:
                    raise RuntimeError("synthetic client close failure")

        def cleanup_failure():
            """Giả lập callback lỗi nhưng vẫn cho ExitStack chạy các callback còn lại."""
            events.append("stack_cleanup")
            raise OSError("synthetic stack cleanup failure")

        with self.assertRaises(ExceptionGroup) as raised:
            with RAGTestIsolation() as guard:
                root = guard.root
                guard.clients.extend([FakeClient("first"), FakeClient("broken", True), FakeClient("last")])
                guard.stack.callback(cleanup_failure)
                raise original
        self.assertEqual(events, ["last", "broken", "first", "stack_cleanup"])
        self.assertEqual(len(raised.exception.exceptions), 3)
        self.assertIs(raised.exception.exceptions[0], original)
        self.assertFalse(root.exists())
        self.assertIs(get_active_rag_isolation(), previous)
        self.assertIs(config._config_instance, previous_config)
        self.assertIs(service._service_singleton, previous_service)
        self.assertIs(chromadb.PersistentClient, previous_factory)

    def test_entry_failure_retains_original_and_cleanup_error(self):
        """Lỗi enter không bị lỗi cleanup che mất và active fixture được khôi phục."""
        from ai_engine.services.rag import config

        previous = get_active_rag_isolation()
        original = ValueError("synthetic initialization failure")
        temporary = TemporaryDirectory()
        root = Path(temporary.name)

        class FailingTemporary:
            """Thư mục giả bao quanh tài nguyên tạm thật, không phải Owner storage."""

            def __enter__(self):
                """Trả về thư mục tạm riêng cho initialization control."""
                return temporary.name

            def __exit__(self, *args):
                """Xóa tài nguyên giả rồi phát cleanup error có chủ đích."""
                temporary.cleanup()
                raise OSError("synthetic temporary cleanup failure")

        with patch("config.rag_test_isolation.TemporaryDirectory", return_value=FailingTemporary()), patch.object(config, "RAGConfig", side_effect=original):
            with self.assertRaises(ExceptionGroup) as raised:
                with RAGTestIsolation():
                    self.fail("Initialization phải thất bại")
        self.assertEqual(len(raised.exception.exceptions), 2)
        self.assertIs(raised.exception.exceptions[0], original)
        self.assertFalse(root.exists())
        self.assertIs(get_active_rag_isolation(), previous)

    def test_method_cleanup_error_does_not_erase_original_failure(self):
        """Result giữ failure nghiệp vụ trước đó và ghi thêm cleanup error."""
        result = self._result()
        try:
            raise AssertionError("synthetic original test failure")
        except AssertionError:
            result.addFailure(self, sys.exc_info())
        result._rag_guard = SimpleNamespace(
            violations=[], __exit__=Mock(side_effect=RuntimeError("synthetic method cleanup failure"))
        )
        result.stopTest(self)
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("synthetic original", result.failures[0][1])
        self.assertIn("synthetic method cleanup", result.errors[0][1])

    def test_suite_joins_late_thread_while_rag_is_active(self):
        """Thread trễ hoàn tất khi RAG còn hoạt động, violation làm suite result fail."""
        from config.test_runner import IsolatedDiscoverRunner
        from config.test_thread_guard import BackgroundThreadLifecycleGuard, get_active_thread_guard

        release = threading.Event()
        events = []
        previous_thread_guard = get_active_thread_guard()

        class SyntheticRAG:
            """Fixture giả ghi lifecycle, không khởi tạo native storage."""

            def __init__(self):
                """Khởi tạo trạng thái kiểm soát và danh sách violation."""
                self.violations, self.active = [], False

            def __enter__(self):
                """Đánh dấu resources đang hoạt động."""
                self.active = True
                return self

            def __exit__(self, *args):
                """Đánh dấu cleanup sau khi thread phải được đồng bộ."""
                events.append("rag_cleanup")
                self.active = False

        fixture = SyntheticRAG()

        class SignallingGuard(BackgroundThreadLifecycleGuard):
            """Bật sự kiện tại join để tránh dựa vào sleep trong regression."""

            def collect_failures(self):
                """Cho thread tiếp tục đúng lúc runner bắt đầu hậu kiểm."""
                release.set()
                return super().collect_failures()

        def late_worker():
            """Đọc trạng thái resource giả và ghi violation trước teardown."""
            if release.wait(timeout=1):
                events.append(("worker", fixture.active))
                fixture.violations.append("synthetic late violation")

        def body(*args, **kwargs):
            """Trả suite result khi thread giả vẫn đang chờ hậu kiểm."""
            threading.Thread(target=late_worker, name="synthetic-late-rag").start()
            return unittest.TestResult()

        guard = SignallingGuard(join_timeout_seconds=1)
        with patch("config.test_runner.RAGTestIsolation", return_value=fixture), patch("config.test_runner.BackgroundThreadLifecycleGuard", return_value=guard), patch("django.test.runner.DiscoverRunner.run_suite", side_effect=body):
            result = IsolatedDiscoverRunner(verbosity=0).run_suite(unittest.TestSuite())
        self.assertEqual(events, [("worker", True), "rag_cleanup"])
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(len(result.failures), 1)
        self.assertIs(get_active_thread_guard(), previous_thread_guard)

    def test_suite_teardown_error_and_late_violation_are_reported(self):
        """Hậu kiểm cuối ghi cả teardown error và violation sinh trong cleanup."""
        from config.test_runner import IsolatedDiscoverRunner
        from config.test_thread_guard import get_active_thread_guard

        previous = get_active_thread_guard()

        class FailingRAG:
            """Resource giả phát lỗi sau khi suite body đã có result."""

            def __init__(self):
                """Khởi tạo danh sách violation riêng."""
                self.violations = []

            def __enter__(self):
                """Trả resource giả mà không mở file hay client."""
                return self

            def __exit__(self, *args):
                """Ghi violation và phát cleanup error có chủ đích."""
                self.violations.append("synthetic cleanup violation")
                raise RuntimeError("synthetic suite teardown failure")

        with patch("config.test_runner.RAGTestIsolation", return_value=FailingRAG()), patch("django.test.runner.DiscoverRunner.run_suite", return_value=unittest.TestResult()):
            result = IsolatedDiscoverRunner(verbosity=0).run_suite(unittest.TestSuite())
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("synthetic suite teardown", result.errors[0][1])
        self.assertIs(get_active_thread_guard(), previous)

    def test_suite_thread_timeout_is_failure_before_cleanup(self):
        """Timeout có giới hạn làm đỏ result; thread giả được giải phóng an toàn trong test."""
        from config.test_runner import IsolatedDiscoverRunner
        from config.test_thread_guard import BackgroundThreadLifecycleGuard

        release, started = threading.Event(), threading.Event()
        events, workers = [], []

        class SyntheticRAG:
            """Resource giả chỉ giải phóng cooperative worker lúc cleanup."""

            def __init__(self):
                """Khởi tạo violation list và trạng thái resource."""
                self.violations = []

            def __enter__(self):
                """Ghi nhận thời điểm resource có hiệu lực."""
                return self

            def __exit__(self, *args):
                """Giải phóng thread giả sau bounded timeout đã được ghi nhận."""
                events.append("cleanup")
                release.set()
                for worker in workers:
                    worker.join(timeout=1)

        def worker_body():
            """Chờ sự kiện explicit, không giữ thread thật sau regression."""
            started.set()
            release.wait(timeout=2)

        def body(*args, **kwargs):
            """Khởi chạy thread giả còn sống khi suite body trả result."""
            worker = threading.Thread(target=worker_body, name="synthetic-timeout-rag")
            workers.append(worker)
            worker.start()
            self.assertTrue(started.wait(timeout=1))
            return unittest.TestResult()

        guard = BackgroundThreadLifecycleGuard(join_timeout_seconds=0.01)
        try:
            with patch("config.test_runner.RAGTestIsolation", return_value=SyntheticRAG()), patch("config.test_runner.BackgroundThreadLifecycleGuard", return_value=guard), patch("django.test.runner.DiscoverRunner.run_suite", side_effect=body):
                result = IsolatedDiscoverRunner(verbosity=0).run_suite(unittest.TestSuite())
            self.assertFalse(result.wasSuccessful())
            self.assertIn("synthetic-timeout-rag", result.failures[0][1])
            self.assertEqual(events, ["cleanup"])
        finally:
            release.set()
            for worker in workers:
                worker.join(timeout=1)
        self.assertTrue(all(not worker.is_alive() for worker in workers))

    def test_initialization_discovery_and_aliases_in_fresh_process(self):
        """Process mới chỉ dùng source copy và canaries giả để kiểm initialization/discovery."""
        repository = Path(__file__).resolve().parents[2]
        excluded = {"data", "__pycache__", ".venv", "node_modules"}
        with TemporaryDirectory(prefix="musictrack-import-probe-") as temp:
            workspace = Path(temp)
            for directory in ("backend", "scripts"):
                for current, dirs, files in os.walk(repository / directory):
                    dirs[:] = [name for name in dirs if name not in excluded]
                    for name in files:
                        if name.endswith(".py"):
                            source = Path(current) / name
                            destination = workspace / source.relative_to(repository)
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(source, destination)
            env = {key: os.environ[key] for key in ("SYSTEMROOT", "PATH", "TEMP", "TMP", "USERPROFILE") if key in os.environ}
            env["PYTHONPATH"] = os.pathsep.join((str(workspace / "backend"), str(workspace)))
            env["DJANGO_SETTINGS_MODULE"] = "config.settings_test"
            code = inspect.getsource(_initialization_discovery_probe) + "\n_initialization_discovery_probe()\n"
            result = subprocess.run([sys.executable, "-c", code], cwd=workspace, env=env,
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            summary = json.loads(result.stdout)
            self.assertEqual(summary["unexpected_accesses"], [])
            self.assertEqual(summary["positive_controls"], 5)
            self.assertFalse(summary["celery_configured_on_package_import"])
            self.assertGreaterEqual(summary["discovered_tests"], 170)
            self.assertEqual(summary["runner_parallel"], 0)

    def test_canonical_backend_command_is_serial_and_isolated(self):
        """Chỉ xác nhận mode serial hiện tại, không tuyên bố hỗ trợ parallel execution."""
        from scripts.verification.registry import build_check_catalog

        repository = Path(__file__).resolve().parents[2]
        commands = build_check_catalog()["backend-tests-coverage"].commands(repository, Path(sys.executable))
        backend_command = commands[0]
        self.assertIn("--settings=config.settings_test", backend_command)
        self.assertFalse(any(value.startswith("--parallel") for value in backend_command))

    def test_test_clients_disable_sdk_dotenv_settings(self):
        """Settings của client test bỏ qua synthetic dotenv kể cả khi SDK mặc định có file."""
        import chromadb
        from ai_engine.services.rag.vectorstore.chroma_store import ChromaStore

        guard = get_active_rag_isolation()
        fake_env = guard.root / "synthetic.env"
        fake_env.write_text("SYNTHETIC_PROBE=fixture", encoding="utf-8")
        with patch.dict(chromadb.config.Settings.model_config, {"env_file": str(fake_env)}):
            with patch("dotenv.main.DotEnv.dict", side_effect=AssertionError("SDK dotenv forbidden")):
                memory = ChromaStore(is_memory=True, embedding_function=DeterministicTestEmbeddingFunction())
                persistent = ChromaStore(persist_dir=str(guard.root / "sdk-persistent"),
                                         embedding_function=DeterministicTestEmbeddingFunction())
                self.assertEqual(memory.count(), 0)
                self.assertEqual(persistent.count(), 0)
        self.assertEqual(fake_env.read_text(encoding="utf-8"), "SYNTHETIC_PROBE=fixture")


def _initialization_discovery_probe():
    """Quan sát import/discovery trong workspace giả, chặn storage trước mọi constructor/I/O."""
    import builtins
    import importlib
    import io
    import json
    from pathlib import Path
    import socket
    import sys
    from unittest.mock import patch

    root = Path.cwd().resolve()
    assert root.name.startswith("musictrack-import-probe-")
    forbidden = [root / "backend/.env", root / "backend/db.sqlite3", root / "backend/ai_engine/data", root / ".env"]
    forbidden[2].mkdir(parents=True)
    for name in (forbidden[0], forbidden[1], forbidden[2] / "bm25.pkl", forbidden[3]):
        name.write_bytes(b"synthetic import canary")
    accesses, controls, phases = [], [], []
    expected = False
    targets = {
        ("chromadb", "PersistentClient"), ("chromadb", "EphemeralClient"), ("chromadb", "Client"),
        ("chromadb.api.client", "Client.__init__"), ("chromadb.api.rust", "RustBindingsAPI.__init__"),
        ("ai_engine.services.rag.config", "get_rag_config"),
    }

    class Denied(RuntimeError):
        """Dừng trước thao tác storage bằng sentinel trong process giả."""

    def deny(label):
        """Ghi nhãn thao tác, không lưu input/output hoặc nội dung canary."""
        (controls if expected else accesses).append(label)
        raise Denied(label)

    def observe(frame, event, arg):
        """Bắt cả captured aliases tại entry của Python factory trước phần thân."""
        if event == "call" and (frame.f_globals.get("__name__"), frame.f_code.co_qualname) in targets:
            deny("storage_constructor_or_config")

    def guarded_open(original):
        """Giữ I/O source bình thường, chặn riêng synthetic production paths."""
        def invoke(file, *args, **kwargs):
            """Từ chối trước open nếu đích là canary path giả đã khai báo."""
            if not isinstance(file, int):
                path = Path(file).resolve()
                if any(path == item or path.is_relative_to(item) for item in forbidden):
                    deny("synthetic_file_access")
            return original(file, *args, **kwargs)

        return invoke

    def phase(label, action):
        """Bật observer cho từng bước và từ chối mọi storage event ngoài control."""
        sys.setprofile(observe)
        try:
            value = action()
            assert sys.getprofile() is observe
            assert not accesses
            phases.append(label)
            return value
        finally:
            sys.setprofile(None)

    with patch.object(builtins, "open", guarded_open(builtins.open)), patch.object(io, "open", guarded_open(io.open)), patch.object(socket, "create_connection", side_effect=lambda *a, **kw: deny("unexpected_network")), patch.object(socket, "getaddrinfo", side_effect=lambda *a, **kw: deny("unexpected_network")), patch.object(socket.socket, "connect", side_effect=lambda *a, **kw: deny("unexpected_network")), patch.object(socket.socket, "connect_ex", side_effect=lambda *a, **kw: deny("unexpected_network")):
        config = phase("config_package", lambda: importlib.import_module("config"))
        configured_on_import = config.celery_app.configured
        settings = phase("test_settings", lambda: importlib.import_module("config.settings_test"))
        assert settings.DATABASES["default"]["NAME"] == ":memory:"
        phase("chromadb_import_after_test_settings", lambda: importlib.import_module("chromadb"))
        django = importlib.import_module("django")
        phase("django_setup", django.setup)
        native = importlib.import_module("chromadb_rust_bindings")
        with patch.object(native, "Bindings", side_effect=lambda *a, **kw: deny("native_constructor")):
            phase("celery_lazy_config", lambda: config.celery_app.conf.task_serializer)
            phase("celery_task_imports", lambda: config.celery_app.autodiscover_tasks(force=True))
            isolation = importlib.import_module("config.rag_test_isolation")

            def fixture_imports():
                """Chạy chính transitive imports và enter/exit fixture mà không tạo store."""
                with isolation.RAGTestIsolation():
                    pass

            phase("fixture_enter_transitive_imports", fixture_imports)
            runner_module = importlib.import_module("config.test_runner")
            runner = runner_module.IsolatedDiscoverRunner(verbosity=0)
            suite = phase("django_discovery", lambda: runner.build_suite(["users", "tracker", "analytics", "ai_engine", "config"]))
            expected = True
            from ai_engine.services.rag.config import get_rag_config as captured_config
            from chromadb import PersistentClient as captured_factory
            from chromadb.api.client import Client as captured_client

            for control in (captured_factory, captured_client, captured_config, native.Bindings, lambda: builtins.open(forbidden[0])):
                sys.setprofile(observe)
                try:
                    control()
                    raise AssertionError("Positive control phải bị chặn")
                except Denied:
                    pass
                finally:
                    sys.setprofile(None)
    assert not accesses and len(controls) == 5
    for name in (forbidden[0], forbidden[1], forbidden[2] / "bm25.pkl", forbidden[3]):
        assert name.read_bytes() == b"synthetic import canary"
    print(json.dumps({"phases": phases, "unexpected_accesses": accesses, "positive_controls": len(controls),
                      "celery_configured_on_package_import": configured_on_import,
                      "discovered_tests": suite.countTestCases(), "runner_parallel": runner.parallel,
                      "scope": "Synthetic Python/native-constructor sentinels; no native integration or OS sandbox claim"}))
