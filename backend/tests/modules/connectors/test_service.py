from app.modules.connectors.service import default_runtime_root
from app.platform.config import REPO_DIR


def test_default_runtime_root_is_stable_across_package_moves() -> None:
    assert default_runtime_root() == REPO_DIR / ".run" / "mcp-runtime"
