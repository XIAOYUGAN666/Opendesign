from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import tomllib

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_official_mcp_bridge_and_frozen_dependencies():
    from langchain.mcp import MCPAdapter
    from fastmcp.client import Client
    from fastmcp.client.group import ClientGroup

    assert all(callable(item) for item in (MCPAdapter, Client, ClientGroup))
    expected = {"langchain": "1.5.2", "fastmcp": "4.0.11", "mcp": "2.2.0"}
    locked = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = {item["name"]: item["version"] for item in locked["package"]}
    for name, frozen in expected.items():
        assert version(name) == packages[name] == frozen
    retired = "langchain-" + "mcp-adapters"
    assert retired not in packages
    with pytest.raises(PackageNotFoundError):
        version(retired)


def test_no_implicit_mcp_discovery_or_retired_composition():
    forbidden = (
        ".mcp" + ".json", "MultiServer" + "MCPClient",
        "RuntimeMCP" + "ToolsMiddleware", "include_runtime_" + "mcp",
        "langchain_mcp_" + "adapters", "LEGACY_CONNECTOR_" + "INSTANCE_ID",
    )
    for path in (ROOT / "src").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for symbol in forbidden:
            assert symbol not in source, (path, symbol)
