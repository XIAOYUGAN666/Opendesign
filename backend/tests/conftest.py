import os
import tempfile
from pathlib import Path

_TEST_RUNTIME_DIR = Path(tempfile.mkdtemp(prefix="opendesign-backend-tests-"))

os.environ.setdefault("OPENDESIGN_ADMIN_DB", str(_TEST_RUNTIME_DIR / "admin.sqlite"))
os.environ.setdefault(
    "OPENDESIGN_KNOWLEDGE_STORAGE_ROOT",
    str(_TEST_RUNTIME_DIR / "knowledge-files"),
)
os.environ.setdefault(
    "OPENDESIGN_KNOWLEDGE_VECTORSTORE_PATH",
    str(_TEST_RUNTIME_DIR / "knowledge-vector"),
)
os.environ.setdefault("OPENDESIGN_KNOWLEDGE_EMBEDDING_MODEL", "text-embedding-3-small")
