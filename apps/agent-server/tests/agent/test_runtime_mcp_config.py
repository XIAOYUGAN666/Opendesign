from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from blockbuster import blockbuster_ctx

import app.agent.params.middleware.runtime_mcp_config as runtime_mcp_config
from app.agent.params.middleware.runtime_mcp_config import (
    LEGACY_CONNECTOR_INSTANCE_ID,
    RuntimeMCPConfigSource,
    RuntimeMCPServerConfig,
    build_mcp_server_config,
    create_local_mcp_http_client,
    create_runtime_mcp_client,
)


CONNECTOR_ID = "ci_0123456789abcdef0123456789abcdef"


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

    with blockbuster_ctx():
        snapshot = await RuntimeMCPConfigSource(path=path).aget_snapshot()

    assert snapshot.servers == ()


def test_valid_stable_connector_server_is_loaded(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                CONNECTOR_ID: {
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
            connector_instance_id=CONNECTOR_ID,
            transport="http",
            url="http://127.0.0.1:8765/mcp",
        ),
    )


def test_exact_legacy_connector_key_is_one_release_migration(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                LEGACY_CONNECTOR_INSTANCE_ID: {
                    "type": "http",
                    "url": "http://127.0.0.1:8765/mcp",
                }
            }
        },
    )

    with caplog.at_level(logging.WARNING):
        snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.errors == ()
    assert snapshot.servers[0].connector_instance_id == LEGACY_CONNECTOR_INSTANCE_ID
    assert "legacy MCP server key" in caplog.text


@pytest.mark.parametrize("name", ["rfem", "ci_ABC", "ci_123", "ci_" + "z" * 32])
def test_non_identity_server_keys_are_rejected(tmp_path: Path, name: str) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {"mcpServers": {name: {"type": "http", "url": "http://127.0.0.1:8765/mcp"}}},
    )

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert "stable connector instance ID" in snapshot.errors[0]


def test_transport_alias_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                CONNECTOR_ID: {"transport": "sse", "url": "http://localhost:9000/sse"}
            }
        },
    )

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.errors == ()
    assert snapshot.servers[0].transport == "sse"


@pytest.mark.parametrize(
    "server",
    [
        {"type": "stdio", "command": "python", "args": ["server.py"]},
        {"type": "http", "url": "https://example.com/mcp"},
        {"type": "http", "url": "http://127.0.0.1:8765/mcp", "headers": {}},
        {"command": "python", "args": ["-m", "provider"]},
    ],
)
def test_unsupported_server_entries_are_skipped(tmp_path: Path, server: dict) -> None:
    path = tmp_path / ".mcp.json"
    write_config(path, {"mcpServers": {CONNECTOR_ID: server}})

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert len(snapshot.errors) == 1


def test_invalid_json_yields_empty_snapshot_with_error(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    path.write_text("{invalid json", encoding="utf-8")

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert "Invalid MCP config JSON" in snapshot.errors[0]


def test_snapshot_reloads_when_mtime_changes(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    source = RuntimeMCPConfigSource(path=path)
    other_connector_id = "ci_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    write_config(
        path,
        {"mcpServers": {CONNECTOR_ID: {"type": "http", "url": "http://127.0.0.1:1/mcp"}}},
    )
    first = source.get_snapshot()
    write_config(
        path,
        {"mcpServers": {other_connector_id: {"type": "http", "url": "http://127.0.0.1:2/mcp"}}},
    )
    path.touch()
    second = source.get_snapshot()

    assert first.servers[0].connector_instance_id == CONNECTOR_ID
    assert second.servers[0].connector_instance_id == other_connector_id


def test_build_mcp_server_config_injects_no_proxy_client() -> None:
    config = build_mcp_server_config(
        RuntimeMCPServerConfig(
            connector_instance_id=CONNECTOR_ID,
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

    result = create_runtime_mcp_client({CONNECTOR_ID: {"transport": "http"}})

    assert result is sentinel
    assert captured["kwargs"] == {
        "tool_name_prefix": True,
        "handle_tool_errors": True,
    }
