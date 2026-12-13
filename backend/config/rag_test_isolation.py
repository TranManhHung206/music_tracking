"""Fixture RAG tạm thời và kiểm soát các biên I/O Python trong kiểm thử."""

from contextlib import ExitStack, contextmanager
import hashlib
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

_PERSISTENT_CLIENT = chromadb.PersistentClient
_EPHEMERAL_CLIENT = chromadb.EphemeralClient
_BM25_METHODS: dict[str, Any] = {}
_ACTIVE_ISOLATION = None


class DeterministicTestEmbeddingFunction(EmbeddingFunction[Documents]):
    """Hàm embedding tất định không dùng mạng dành cho kiểm thử ChromaDB ngoại tuyến."""

    def __init__(self, dim: int = 384) -> None:
        """Khởi tạo bộ sinh vector băm SHA-256 với số chiều cố định."""
        self.dim = dim

    def __call__(self, input: Documents) -> Embeddings:
        """Chuyển danh sách văn bản thành vector chuẩn hóa L2 hoàn toàn tất định."""
        vectors: list[list[float]] = []
        for doc in input:
            text = (doc or "").lower()
            tokens = [tok for tok in text.split() if tok]
            features = list(tokens)
            for i in range(max(0, len(text) - 2)):
                gram = text[i : i + 3]
                if gram.strip():
                    features.append(gram)
            if not features:
                features = ["__empty__"]

            vec = [0.0] * self.dim
            for feat in features:
                digest = hashlib.sha256(feat.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % self.dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign

            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0.0:
                vec = [v / norm for v in vec]
            else:
                vec[0] = 1.0
            vectors.append(vec)
        return vectors

    @staticmethod
    def name() -> str:
        """Trả về tên định danh chuẩn cho embedding test."""
        return "deterministic_test_hash_v1"

    def get_config(self) -> dict[str, Any]:
        """Trả về cấu hình có thể tuần tự hóa của embedding test."""
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "DeterministicTestEmbeddingFunction":
        """Khởi tạo lại embedding test từ từ điển cấu hình."""
        return DeterministicTestEmbeddingFunction(dim=int(config.get("dim", 384)))


class UnexpectedRAGPathError(RuntimeError):
    """Báo truy cập store ngoài thư mục tạm trước khi thực hiện I/O."""


def get_active_rag_isolation():
    """Trả về fixture đang bảo vệ bài kiểm thử hiện tại."""
    return _ACTIVE_ISOLATION


class RAGTestIsolation:
    """Cô lập factory, singleton và store; không phải filesystem sandbox của hệ điều hành."""

    def __init__(self):
        """Chuẩn bị danh sách tài nguyên và vi phạm của một test."""
        self.stack = ExitStack()
        self.clients = []
        self.violations: list[str] = []
        self.expected_depth = 0

    def check_path(self, path) -> None:
        """Từ chối đường dẫn ngoài vùng store tạm, kể cả đường dẫn qua symlink."""
        if not Path(path).resolve().is_relative_to(self.root):
            if not self.expected_depth:
                self.violations.append("RAG path outside temporary test store")
            raise UnexpectedRAGPathError("RAG path outside temporary test store")

    @contextmanager
    def expect_forbidden_path(self):
        """Cho phép negative control bắt ngoại lệ mà không che vi phạm ngoài ngữ cảnh."""
        self.expected_depth += 1
        try:
            yield
        finally:
            self.expected_depth -= 1

    def _persistent_client(self, path="./chroma", *args, **kwargs):
        """Kiểm tra đường dẫn trước khi Chroma native mở persistent store."""
        self.check_path(path)
        if not args and kwargs.get("settings") is None:
            kwargs["settings"] = chromadb.config.Settings(_env_file=None)
        client = _PERSISTENT_CLIENT(path, *args, **kwargs)
        self.clients.append(client)
        return client

    def _ephemeral_client(self, *args, **kwargs):
        """Ghi nhận client trong bộ nhớ để đóng đúng phạm vi khi test kết thúc."""
        if not args and kwargs.get("settings") is None:
            kwargs["settings"] = chromadb.config.Settings(_env_file=None)
        client = _EPHEMERAL_CLIENT(*args, **kwargs)
        self.clients.append(client)
        return client

    def _guard_bm25_method(self, method):
        """Bọc I/O BM25 để kiểm tra đường dẫn trước cả exists/open/unlink."""
        def guarded(store, *args, **kwargs):
            """Kiểm tra đích của BM25 trước thao tác đọc, ghi hoặc xóa."""
            self.check_path(store.persist_path)
            return method(store, *args, **kwargs)

        return guarded

    def __enter__(self):
        """Cài cấu hình tạm và inject stores trước khi constructor dịch vụ chạy."""
        global _ACTIVE_ISOLATION
        self.previous = _ACTIVE_ISOLATION
        from ai_engine.services.assistant import service as assistant_service
        from ai_engine.services.rag import config, service
        from ai_engine.services.rag.vectorstore.bm25_store import BM25Store
        from ai_engine.services.rag.vectorstore.chroma_store import ChromaStore

        try:
            temp = self.stack.enter_context(TemporaryDirectory(prefix="musictrack-test-rag-"))
            self.root = Path(temp).resolve()
            self.config = config.RAGConfig(
                data_dir=self.root,
                chroma_persist_dir=self.root / "chroma",
                bm25_persist_path=self.root / "bm25.pkl",
                collection_name=f"test_{uuid4().hex}",
            )
            self.stack.enter_context(patch.object(config, "_config_instance", self.config))
            self.stack.enter_context(patch.object(service, "_service_singleton", None))
            self.stack.enter_context(patch.object(assistant_service, "_assistant_singleton", None))
            self.stack.enter_context(patch.object(chromadb, "PersistentClient", self._persistent_client))
            self.stack.enter_context(patch.object(chromadb, "EphemeralClient", self._ephemeral_client))

            def isolated_chroma(*args, **kwargs):
                """Inject embedding tất định và client in-memory vào default service factory."""
                kwargs.setdefault("is_memory", True)
                kwargs.setdefault("embedding_function", DeterministicTestEmbeddingFunction())
                return ChromaStore(*args, **kwargs)

            self.stack.enter_context(patch.object(service, "ChromaStore", isolated_chroma))
            for name in ("__init__", "load", "persist", "clear"):
                _BM25_METHODS.setdefault(name, getattr(BM25Store, name))

            def isolated_bm25(store, persist_path=None):
                """Chọn và kiểm tra đường dẫn BM25 trước constructor gốc."""
                chosen = persist_path if persist_path is not None else config.get_rag_config().bm25_persist_path
                self.check_path(chosen)
                _BM25_METHODS["__init__"](store, persist_path=chosen)

            self.stack.enter_context(patch.object(BM25Store, "__init__", isolated_bm25))
            for name in ("load", "persist", "clear"):
                self.stack.enter_context(patch.object(BM25Store, name, self._guard_bm25_method(_BM25_METHODS[name])))
            _ACTIVE_ISOLATION = self
            return self
        except BaseException as exc:
            self.__exit__(type(exc), exc, exc.__traceback__)
            raise

    def __exit__(self, exc_type, exc_value, traceback):
        """Thử đóng mọi client, khôi phục trạng thái và giữ đầy đủ lỗi gốc/cleanup."""
        global _ACTIVE_ISOLATION
        failures = []
        for client in reversed(self.clients):
            try:
                client.close()
            except BaseException as error:
                failures.append(error)
        try:
            self.stack.close()
        except BaseException as error:
            failures.append(error)
        finally:
            _ACTIVE_ISOLATION = self.previous
            if self.previous is not None:
                self.previous.violations.extend(self.violations)
        if failures:
            if exc_value is not None:
                failures.insert(0, exc_value)
            raise BaseExceptionGroup("RAG isolation cleanup failed", failures) from None
