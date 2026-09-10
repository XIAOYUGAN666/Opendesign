from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-runtime-binding-tests"
TAURI_TOKEN = "tauri-token-runtime-binding-tests"
AGENT_TOKEN = "agent-token-runtime-binding-tests"


def _migration_config(database_url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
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


def _clear_projects(database_url: str) -> None:
    from sqlalchemy import create_engine, text

    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM workspace_bindings"))
            connection.execute(text("DELETE FROM projects"))
    finally:
        engine.dispose()


def _headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def test_agent_internal_system_project_and_runtime_binding_contract(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_projects(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        first = client.put(
            "/api/internal/v1/projects/legacy-default",
            headers=_headers(AGENT_TOKEN),
            json={"displayName": "OpenDesign", "workspaceKind": "managed"},
        )
        second = client.put(
            "/api/internal/v1/projects/legacy-default",
            headers=_headers(AGENT_TOKEN),
            json={"displayName": "OpenDesign", "workspaceKind": "managed"},
        )

        assert first.status_code == 200
        assert second.status_code == 200
        assert first.json()["id"] == second.json()["id"]
        assert first.json()["systemKey"] == "legacy-default"
        assert first.json()["primaryWorkspace"]["bindingVersion"] == 1

        from sqlalchemy import create_engine, text

        engine = create_engine(postgres_url)
        try:
            with engine.connect() as connection:
                root = connection.execute(
                    text(
                        "SELECT canonical_root_private FROM workspace_bindings WHERE project_id = :project_id"
                    ),
                    {"project_id": first.json()["id"]},
                ).scalar_one()
            assert Path(root).is_dir()
        finally:
            engine.dispose()

        ordinary = client.post(
            "/api/v1/projects",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "managed", "name": "OpenDesign"},
        )
        assert ordinary.status_code == 201
        catalog = client.get(
            "/api/v1/projects?includeArchived=true",
            headers=_headers(PUBLIC_TOKEN),
        )
        assert catalog.status_code == 200
        assert [project["name"] for project in catalog.json()] == [
            "OpenDesign（默认）",
            "OpenDesign",
        ]

        project_id = first.json()["id"]
        binding = client.get(
            f"/api/internal/v1/projects/{project_id}/runtime-binding?bindingVersion=1",
            headers=_headers(AGENT_TOKEN),
        )
        assert binding.status_code == 200, binding.text
        assert set(binding.json()) == {
            "projectId",
            "workspaceBindingVersion",
            "projectStatus",
            "bindingAvailability",
            "syncPolicyVersion",
        }
        assert binding.json() == {
            "projectId": project_id,
            "workspaceBindingVersion": 1,
            "projectStatus": "active",
            "bindingAvailability": "available",
            "syncPolicyVersion": 1,
        }

        stale = client.get(
            f"/api/internal/v1/projects/{project_id}/runtime-binding?bindingVersion=2",
            headers=_headers(AGENT_TOKEN),
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["category"] == "WORKSPACE_BINDING_CHANGED"

        archived = client.patch(
            f"/api/v1/projects/{project_id}",
            headers=_headers(PUBLIC_TOKEN),
            json={"archive": True},
        )
        assert archived.status_code == 200
        archived_binding = client.get(
            f"/api/internal/v1/projects/{project_id}/runtime-binding?bindingVersion=1",
            headers=_headers(AGENT_TOKEN),
        )
        assert archived_binding.status_code == 409
        assert archived_binding.json()["error"]["category"] == "PROJECT_ARCHIVED"

        assert (
            client.put(
                "/api/internal/v1/projects/legacy-default",
                headers=_headers(PUBLIC_TOKEN),
                json={"displayName": "OpenDesign", "workspaceKind": "managed"},
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/api/internal/v1/projects/legacy-default",
                headers=_headers(TAURI_TOKEN),
                json={"displayName": "OpenDesign", "workspaceKind": "managed"},
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/api/internal/v1/projects/legacy-default",
                json={"displayName": "OpenDesign", "workspaceKind": "managed"},
            ).status_code
            == 401
        )

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        assert all("runtime-binding" not in path for path in openapi.json()["paths"])
