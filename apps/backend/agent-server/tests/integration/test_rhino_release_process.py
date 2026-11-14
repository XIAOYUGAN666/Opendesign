"""Exercise the portable Rhino archive through standard MCP stdio."""

import os
from pathlib import Path

import pytest

from app.agent.plugin_runtime.mcp.transport import connect_stdio
from app.agent.plugin_runtime.package.trust import digest


@pytest.mark.asyncio
async def test_portable_rhino_connector_discovers_tools():
    configured = os.environ.get("TEST_RHINO_PORTABLE_ROOT")
    if not configured:
        pytest.skip("set TEST_RHINO_PORTABLE_ROOT to an independently verified Rhino artifact")
    root = Path(configured)
    command = "./runtime/python/python.exe"
    async with connect_stdio(root, command, ["-m", "rhino_mcp.stdio"], digest((root / command[2:]).read_bytes())) as tools:
        assert "get_document_summary" in tools
