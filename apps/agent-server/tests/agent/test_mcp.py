from __future__ import annotations

import json
from pathlib import Path

from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    build_mcp_server_config,
)


def test_mcp_example_config_is_valid() -> None:
    example_path = Path(__file__).resolve().parents[2] / ".mcp.example.json"

    snapshot = RuntimeMCPConfigSource(path=example_path).get_snapshot()

    assert snapshot.errors == ()
    assert len(snapshot.servers) == 1
    server = snapshot.servers[0]
    assert server.connector_instance_id == "ci_0123456789abcdef0123456789abcdef"
    assert server.transport == "http"
    assert server.url == "http://127.0.0.1:8765/mcp"


def test_mcp_example_contains_only_connection_fields() -> None:
    example_path = Path(__file__).resolve().parents[2] / ".mcp.example.json"
    payload = json.loads(example_path.read_text(encoding="utf-8"))

    assert payload == {
        "mcpServers": {
            "ci_0123456789abcdef0123456789abcdef": {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
            }
        }
    }


def test_runtime_mcp_client_config_uses_loopback_no_proxy_factory() -> None:
    example_path = Path(__file__).resolve().parents[2] / ".mcp.example.json"
    snapshot = RuntimeMCPConfigSource(path=example_path).get_snapshot()

    config = build_mcp_server_config(snapshot.servers[0])

    assert config["transport"] == "http"
    assert config["url"] == "http://127.0.0.1:8765/mcp"
    assert callable(config["httpx_client_factory"])
