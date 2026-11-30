from __future__ import annotations

from pathlib import Path
from uuid import UUID

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.interfaces.api.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
PUBLIC_TOKEN = "public-token-runtime-binding-tests"
TAURI_TOKEN = "tauri-token-runtime-binding-tests"
AGENT_TOKEN = "agent-token-runtime-binding-tests"


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token=PUBLIC_TOKEN,
        api_server_tauri_token=TAURI_TOKEN,
        api_server_agent_token=AGENT_TOKEN,
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def _clear_workspace(database_url: str, workspace_id: UUID) -> None:
    from sqlalchemy import create_engine, text

    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM workspace_bindings WHERE workspace_id = :id"),
                {"id": workspace_id},
            )
            connection.execute(text("DELETE FROM workspaces WHERE id = :id"), {"id": workspace_id})
    finally:
        engine.dispose()


def _headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def test_agent_internal_runtime_binding_contract(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "managed", "name": "Runtime binding workspace"},
        )
        assert created.status_code == 201
        assert created.json()["systemKey"] is None

        workspace_id = created.json()["id"]
        binding_version = created.json()["primaryWorkspace"]["bindingVersion"]
        binding = client.get(
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding"
            f"?bindingVersion={binding_version}",
            headers=_headers(AGENT_TOKEN),
        )
        assert binding.status_code == 200, binding.text
        assert set(binding.json()) == {
            "workspaceId",
            "workspaceBindingVersion",
            "workspaceStatus",
            "bindingAvailability",
            "syncPolicyVersion",
        }
        assert binding.json() == {
            "workspaceId": workspace_id,
            "workspaceBindingVersion": binding_version,
            "workspaceStatus": "active",
            "bindingAvailability": "available",
            "syncPolicyVersion": 1,
        }

        stale = client.get(
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding"
            f"?bindingVersion={binding_version + 1}",
            headers=_headers(AGENT_TOKEN),
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["category"] == "WORKSPACE_BINDING_CHANGED"

        assert (
            client.get(
                f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding"
                f"?bindingVersion={binding_version}",
                headers=_headers(PUBLIC_TOKEN),
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding"
                f"?bindingVersion={binding_version}",
                headers=_headers(TAURI_TOKEN),
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding"
                f"?bindingVersion={binding_version}",
            ).status_code
            == 401
        )

        archived = client.patch(
            f"/api/v1/workspaces/{workspace_id}",
            headers=_headers(PUBLIC_TOKEN),
            json={"archive": True},
        )
        assert archived.status_code == 200
        archived_binding = client.get(
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding"
            f"?bindingVersion={binding_version}",
            headers=_headers(AGENT_TOKEN),
        )
        assert archived_binding.status_code == 409
        assert archived_binding.json()["error"]["category"] == "WORKSPACE_ARCHIVED"

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        assert all("runtime-binding" not in path for path in openapi.json()["paths"])
    _clear_workspace(postgres_url, UUID(workspace_id))
