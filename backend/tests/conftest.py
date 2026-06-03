import os
import tempfile
from pathlib import Path

_TEST_RUNTIME_DIR = Path(tempfile.mkdtemp(prefix="opendesign-backend-tests-"))

os.environ.setdefault("OPENDESIGN_ADMIN_DB", str(_TEST_RUNTIME_DIR / "admin.sqlite"))
os.environ.setdefault(
    "OPENDESIGN_TASK_SYSTEM_DB",
    str(_TEST_RUNTIME_DIR / "tasks.sqlite"),
)


def pytest_configure() -> None:
    # 测试环境固定使用本地桩，避免依赖外部 RFEM MCP Server。
    os.environ["RFEM_MCP_MODE"] = "stub"
