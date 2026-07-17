from __future__ import annotations

import json
from pathlib import Path

import pytest
from blockbuster import blockbuster_ctx

from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    RuntimeMCPServerConfig,
    build_mcp_server_config,
    create_local_mcp_http_client,
    create_runtime_mcp_client,
)
import app.agent.params.middleware.runtime_mcp_config as runtime_mcp_config


def write_config(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def test_missing_config_yields_empty_snapshot(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.path == path
    assert snapshot.mtime_ns is None
    assert snapshot.servers == ()
    assert snapshot.errors == ()


@pytest.mark.asyncio
async def test_async_snapshot_keeps_file_io_off_event_loop(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    source = RuntimeMCPConfigSource(path=path)

    with blockbuster_ctx():
        snapshot = await source.aget_snapshot()

    assert snapshot.path == path
    assert snapshot.mtime_ns is None
    assert snapshot.servers == ()
    assert snapshot.errors == ()


def test_valid_loopback_http_server_is_loaded(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                "dlubal_rfem": {
                    "type": "http",
                    "url": "http://127.0.0.1:8765/mcp",
                }
            }
        },
    )

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.errors == ()
    assert snapshot.servers == (
        RuntimeMCPServerConfig(
            name="dlubal_rfem",
            transport="http",
            url="http://127.0.0.1:8765/mcp",
        ),
    )


def test_transport_alias_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                "demo": {
                    "transport": "sse",
                    "url": "http://localhost:9000/sse",
                }
            }
        },
    )

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.errors == ()
    assert snapshot.servers[0].transport == "sse"


@pytest.mark.parametrize(
    ("name", "server"),
    [
        (
            "stdio",
            {
                "type": "stdio",
                "command": "python",
                "args": ["server.py"],
            },
        ),
        (
            "remote",
            {
                "type": "http",
                "url": "https://example.com/mcp",
            },
        ),
        (
            "headers",
            {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
                "headers": {"Authorization": "Bearer token"},
            },
        ),
        (
            "auth",
            {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
                "auth": "desktop-only",
            },
        ),
        (
            "command",
            {
                "command": "python",
                "args": ["-m", "dlubal_rfem_mcp.worker"],
            },
        ),
        (
            "tool_filter",
            {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
                "allowedTools": ["health_check"],
            },
        ),
    ],
)
def test_unsupported_server_entries_are_skipped(
    tmp_path: Path,
    name: str,
    server: dict,
) -> None:
    path = tmp_path / ".mcp.json"
    write_config(path, {"mcpServers": {name: server}})

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert len(snapshot.errors) == 1
    assert name in snapshot.errors[0]


def test_invalid_json_yields_empty_snapshot_with_error(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    path.write_text("{invalid json", encoding="utf-8")

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert len(snapshot.errors) == 1
    assert "Invalid MCP config JSON" in snapshot.errors[0]


def test_snapshot_reloads_when_mtime_changes(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    source = RuntimeMCPConfigSource(path=path)

    write_config(
        path,
        {"mcpServers": {"a": {"type": "http", "url": "http://127.0.0.1:1/mcp"}}},
    )
    first = source.get_snapshot()

    write_config(
        path,
        {"mcpServers": {"b": {"type": "http", "url": "http://127.0.0.1:2/mcp"}}},
    )
    path.touch()
    second = source.get_snapshot()

    assert first.servers[0].name == "a"
    assert second.servers[0].name == "b"


def test_build_mcp_server_config_injects_no_proxy_client() -> None:
    config = build_mcp_server_config(
        RuntimeMCPServerConfig(
            name="dlubal_rfem",
            transport="http",
            url="http://127.0.0.1:8765/mcp",
        )
    )

    assert config == {
        "transport": "http",
        "url": "http://127.0.0.1:8765/mcp",
        "httpx_client_factory": create_local_mcp_http_client,
    }


@pytest.mark.asyncio
async def test_local_mcp_http_client_ignores_system_proxy_settings() -> None:
    client = create_local_mcp_http_client()
    try:
        assert getattr(client, "_trust_env") is False
    finally:
        await client.aclose()


def test_runtime_mcp_client_uses_official_prefixed_tool_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    sentinel = object()

    def fake_client(connections, **kwargs):
        captured["connections"] = connections
        captured["kwargs"] = kwargs
        return sentinel

    monkeypatch.setattr(runtime_mcp_config, "MultiServerMCPClient", fake_client)

    result = create_runtime_mcp_client({"source_cad": {"transport": "http"}})

    assert result is sentinel
    assert captured["kwargs"] == {
        "tool_name_prefix": True,
        "handle_tool_errors": True,
    }
