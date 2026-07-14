from __future__ import annotations

import importlib.util
from pathlib import Path


def test_rfem_mcp_package_uses_short_provider_package_name() -> None:
    assert importlib.util.find_spec("dlubal_rfem_mcp") is not None
    assert importlib.util.find_spec("dlubal_rfem_mcp_server") is None


def test_rfem_mcp_package_splits_server_tools_and_settings_modules() -> None:
    package_dir = Path(__file__).parents[1] / "dlubal_rfem_mcp"

    assert (package_dir / "server.py").is_file()
    assert (package_dir / "tools.py").is_file()
    assert (package_dir / "settings.py").is_file()
    assert (package_dir / "script_runner.py").is_file()
    assert (package_dir / "worker.py").is_file()
    assert not (package_dir / "app.py").exists()
    assert not (package_dir / "config.py").exists()


def test_rfem_mcp_package_has_module_entrypoint_and_no_top_level_server() -> None:
    package_root = Path(__file__).parents[1]
    package_dir = package_root / "dlubal_rfem_mcp"

    assert (package_dir / "__main__.py").is_file()
    assert not (package_root / "server.py").exists()
