from __future__ import annotations

import asyncio
from pathlib import Path

from blockbuster import blockbuster_ctx
from fastapi.testclient import TestClient

from app.api.app import app
from app.modules.connectors.discovery import mcp_client_connection_config
from app.modules.connectors.models import CapabilityDescriptor
from app.modules.connectors.service import McpRuntimeService


def test_connector_list_uses_new_api_paths(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr(
        "app.modules.connectors.api.mcp_runtime_service",
        lambda: service,
    )

    response = TestClient(app).get("/api/mcp/connectors")

    assert response.status_code == 200
    body = response.json()
    assert "catalog_revision" in body
    assert body["items"][0]["connector_id"] == "rfem"
    assert body["items"][0]["runtime_type"] == "local_http"


def test_thread_mcp_settings_round_trip(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr("app.modules.connectors.api.mcp_runtime_service", lambda: service)
    client = TestClient(app)

    saved = client.put(
        "/api/threads/thread-1/mcp",
        json={
            "catalog_revision": "rev-1",
            "connectors": {
                "rfem": {
                    "enabled": True,
                    "profile": "model_editing",
                    "enabled_tools": ["mcp__rfem__create_nodes"],
                    "disabled_tools": ["mcp__rfem__run_rfem_script"],
                }
            },
        },
    )
    loaded = client.get("/api/threads/thread-1/mcp")

    assert saved.status_code == 200
    assert loaded.status_code == 200
    assert loaded.json()["connectors"]["rfem"]["profile"] == "model_editing"
    assert loaded.json()["connectors"]["rfem"]["enabled_tools"] == [
        "mcp__rfem__create_nodes",
    ]
    assert loaded.json()["skill_injections"] == [
        {"connector_id": "rfem", "name": "dlubal-rfem", "level": "medium"}
    ]


def test_connector_secret_and_logs(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr(
        "app.modules.connectors.api.mcp_runtime_service",
        lambda: service,
    )
    client = TestClient(app)

    secret = client.post(
        "/api/mcp/connectors/rfem/secrets",
        json={"key": "dlubal_api_key", "value": "ak-secret"},
    )
    logs = client.get("/api/mcp/connectors/rfem/logs?lines=20")

    assert secret.status_code == 200
    assert secret.json()["configured"] is True
    assert logs.status_code == 200
    assert logs.json()["connector_id"] == "rfem"


def test_connector_discovery_does_not_block_event_loop(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    service.write_secret("rfem", "dlubal_api_key", "ak-secret")
    service.write_secret("rfem", "internal_token", "token-rfem")

    async def fake_discover_http_capabilities(manifest, client_config):
        assert manifest.id == "rfem"
        assert client_config["headers"]["Authorization"] == "Bearer token-rfem"
        return [
            CapabilityDescriptor(
                type="tool",
                connector_id="rfem",
                name="health_check",
                canonical_name="mcp__rfem__health_check",
            )
        ]

    monkeypatch.setattr(
        "app.modules.connectors.discovery.discover_http_capabilities",
        fake_discover_http_capabilities,
    )

    async def run():
        with blockbuster_ctx():
            return await service.discover("rfem")

    catalog = asyncio.run(run())

    assert catalog["tools"][0]["canonical_name"] == "mcp__rfem__health_check"


def test_loopback_mcp_http_client_ignores_proxy_environment(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost,::1,127.0.0.0/8,::1/128")

    config = mcp_client_connection_config(
        {
            "transport": "http",
            "url": "http://127.0.0.1:8000/mcp",
        }
    )

    factory = config["httpx_client_factory"]
    client = factory()
    try:
        assert client._trust_env is False
    finally:
        asyncio.run(client.aclose())


def test_assistant_ui_mcp_storage_round_trip(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr("app.modules.connectors.api.mcp_runtime_service", lambda: service)
    client = TestClient(app)

    saved = client.put(
        "/api/threads/thread-a/mcp/storage",
        json={
            "servers": [
                {
                    "id": "rfem",
                    "name": "RFEM",
                    "transport": "http",
                    "url": "http://127.0.0.1:8100/mcp",
                    "auth": {"type": "bearer", "token_ref": "rfem.internal_token"},
                    "profile": "read_only",
                    "connected": True,
                }
            ]
        },
    )
    loaded = client.get("/api/threads/thread-a/mcp/storage")

    assert saved.status_code == 200
    assert loaded.status_code == 200
    assert loaded.json()["servers"][0]["id"] == "rfem"
    assert loaded.json()["servers"][0]["connected"] is True
    assert loaded.json()["servers"][0]["profile"] == "read_only"
