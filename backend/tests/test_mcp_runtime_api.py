from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.app import app
from app.mcp_runtime.service import McpRuntimeService


def test_connector_list_uses_new_api_paths(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr(
        "app.api.routers.mcp_runtime_connectors.mcp_runtime_service",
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
    monkeypatch.setattr("app.api.routers.thread_mcp.mcp_runtime_service", lambda: service)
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
        "app.api.routers.mcp_runtime_connectors.mcp_runtime_service",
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
