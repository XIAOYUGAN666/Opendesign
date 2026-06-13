import os
import tempfile
from pathlib import Path

_TEST_RUNTIME_DIR = Path(tempfile.mkdtemp(prefix="opendesign-backend-tests-"))

os.environ.setdefault("OPENDESIGN_ADMIN_DB", str(_TEST_RUNTIME_DIR / "admin.sqlite"))
