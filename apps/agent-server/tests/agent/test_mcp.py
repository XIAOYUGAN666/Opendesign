from __future__ import annotations

from pathlib import Path

from app.agent.params.middleware.runtime_mcp import (
    RFEM_MCP_ENDPOINT,
    build_rfem_mcp_server_config,
)


def test_rfem_mcp_endpoint_is_fixed(monkeypatch) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_SERVER_CONFIG_PATH", "ignored.json")
    monkeypatch.setenv("RFEM_MCP_ENDPOINT", "http://127.0.0.1:9999/mcp")

    assert build_rfem_mcp_server_config()["dlubal_rfem"]["url"] == RFEM_MCP_ENDPOINT
    assert RFEM_MCP_ENDPOINT == "http://127.0.0.1:8765/mcp"


def test_agent_server_does_not_read_current_json_for_mcp_tools() -> None:
    agent_source = Path("app/agent/agent.py").read_text(encoding="utf-8")

    assert "OPENDESIGN_MCP_SERVER_CONFIG_PATH" not in agent_source
    assert "mcp_server_config_path" not in agent_source
    assert "read_mcp_server_config" not in agent_source
