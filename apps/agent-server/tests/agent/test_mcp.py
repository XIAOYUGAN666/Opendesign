from __future__ import annotations

from app.agent.params.middleware.runtime_mcp import (
    RFEM_MCP_ENDPOINT,
    build_rfem_mcp_server_config,
)


def test_rfem_mcp_endpoint_is_fixed(monkeypatch) -> None:
    monkeypatch.setenv("RFEM_MCP_ENDPOINT", "http://127.0.0.1:9999/mcp")

    assert build_rfem_mcp_server_config()["dlubal_rfem"]["url"] == RFEM_MCP_ENDPOINT
    assert RFEM_MCP_ENDPOINT == "http://127.0.0.1:8765/mcp"
