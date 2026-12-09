"""
Pipeline dieu phoi quet va phan doan toan bo Codebase va Tai lieu.
"""

import os
from pathlib import Path
from ..schemas import CodeChunk
from .python_chunker import PythonASTChunker
from .doc_chunker import MarkdownDocChunker
from ..config import get_rag_config
from ai_engine.services.security_guard import contains_sensitive_leak

EXCLUDED_DIR_NAMES = {
    "__pycache__",
    ".venv",
    "venv",
    "migrations",
    ".git",
    "node_modules",
    "dist",
    "build",
    "chroma_db",
    "data",
    "docs",
    "owner_md",
    ".agents",
}

EXCLUDED_FILE_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".sqlite3",
    ".log",
    ".png",
    ".jpg",
    ".jpeg",
    ".pdf",
    ".pkl",
}


class IngestionPipeline:
    """Dieu phoi quet thu muc, chon chunker phu hop va tra ve danh sach chunks."""

    def __init__(self, workspace_root: Path | None = None):
        config = get_rag_config()
        self.workspace_root = workspace_root or config.workspace_root
        self.py_chunker = PythonASTChunker()
        self.doc_chunker = MarkdownDocChunker()

    def run(self) -> list[CodeChunk]:
        """Thực thi quét codebase dùng chung allowlist kiểm soát đường dẫn cho run() và chunk_single_file()."""
        all_chunks: list[CodeChunk] = []

        # 1. Quét Backend Python files qua cùng source allowlist với chunk_single_file()
        backend_dir = self.workspace_root / "backend"
        if backend_dir.exists():
            for root, dirs, files in os.walk(backend_dir):
                dirs[:] = [d for d in dirs if d not in EXCLUDED_DIR_NAMES]
                for file_name in files:
                    file_path = Path(root) / file_name
                    all_chunks.extend(self.chunk_single_file(file_path))

        # 2. Quét duy nhất tài liệu công khai gốc: README.md qua cùng source allowlist
        readme_path = self.workspace_root / "README.md"
        if readme_path.exists():
            all_chunks.extend(self.chunk_single_file(readme_path))

        return all_chunks

    def _is_allowed_source_file(self, file_path: Path) -> bool:
        """Kiểm tra tệp (cả đường dẫn gốc và sau resolve) có thuộc allowlist hợp lệ trong workspace_root hay không."""
        resolved_root = self.workspace_root.resolve()
        try:
            resolved_file = file_path.resolve()
            resolved_rel = resolved_file.relative_to(resolved_root).as_posix()
        except ValueError:
            return False

        # Chặn cả đường dẫn trước khi resolve nếu đi qua thư mục loại trừ
        try:
            raw_rel = file_path.relative_to(self.workspace_root).as_posix()
            if any(part in EXCLUDED_DIR_NAMES for part in raw_rel.split("/")[:-1]):
                return False
        except ValueError:
            pass

        rel_parts = resolved_rel.split("/")
        if any(part in EXCLUDED_DIR_NAMES for part in rel_parts[:-1]):
            return False

        if resolved_rel == "README.md":
            return True
        return resolved_rel.startswith("backend/") and resolved_file.suffix.lower() == ".py"

    def chunk_single_file(self, file_path: Path) -> list[CodeChunk]:
        """Phân đoạn một tệp đơn lẻ tuân thủ đúng strict allowlist như run()."""
        if not file_path.exists() or not self._is_allowed_source_file(file_path):
            return []

        rel_path = file_path.resolve().relative_to(self.workspace_root.resolve()).as_posix()
        suffix = file_path.suffix.lower()

        if suffix == ".py":
            app_name = self._detect_app_name(rel_path)
            raw_chunks = self.py_chunker.chunk_file(file_path, rel_path, app_name)
            return [c for c in raw_chunks if not self._is_sensitive_doc_chunk(c)]
        if suffix in [".md", ".markdown"]:
            raw_chunks = self.doc_chunker.chunk_file(file_path, rel_path)
            return [c for c in raw_chunks if not self._is_sensitive_doc_chunk(c)]

        return []

    def _is_sensitive_doc_chunk(self, chunk: CodeChunk) -> bool:
        """Loai bo chunk chua mau .env cai dat dev hoac system prompt noi bo khoi chi muc RAG."""
        rel_path = chunk.metadata.path.replace("\\", "/")
        heading_lower = (chunk.metadata.heading_path or "").lower()
        text = chunk.text or ""

        if rel_path.endswith("assistant/security_guard.py") or rel_path.endswith("services/security_guard.py"):
            return True

        if rel_path == "README.md":
            if contains_sensitive_leak(text):
                return True
            if "cấu hình biến môi trường" in heading_lower or ".env" in text.lower():
                return True

        if contains_sensitive_leak(text):
            return True

        return False

    def _detect_app_name(self, rel_path: str) -> str | None:
        """Trich xuat ten Django app tu duong dan tuong doi."""
        parts = rel_path.split("/")
        if len(parts) >= 2 and parts[0] == "backend":
            return parts[1]
        return None
