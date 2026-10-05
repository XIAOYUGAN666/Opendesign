from __future__ import annotations

from pathlib import Path
from uuid import UUID

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]


def test_unlisting_preserves_binding_files_and_runtime_access(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    public = {"authorization": "Bearer public-token-for-integration-tests"}
    agent = {"authorization": "Bearer agent-token-for-integration-tests"}
    tauri = {"authorization": "Bearer tauri-token-for-integration-tests"}
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces", headers=public, json={"kind": "managed", "name": "Listing test"}
        ).json()
        workspace_id = created["id"]
        route = f"/api/v1/workspaces/{workspace_id}"
        display_route = f"/api/internal/v1/workspaces/{workspace_id}/workspace-display"
        for denied in (public, agent):
            assert client.get(display_route, headers=denied).status_code == 403
        display = client.get(display_route, headers=tauri)
        assert display.status_code == 200
        root = Path(display.json()["displayPath"])
        marker = root / "retained.txt"
        marker.write_text("keep", encoding="utf-8")
        for _ in range(2):
            removed = client.patch(route, headers=public, json={"isListed": False})
            assert removed.status_code == 200
            assert removed.json()["isListed"] is False
            assert removed.json()["status"] == "active"
            assert removed.json()["primaryWorkspace"] == created["primaryWorkspace"]
        assert workspace_id not in {
            item["id"] for item in client.get("/api/v1/workspaces", headers=public).json()
        }
        assert workspace_id in {
            item["id"]
            for item in client.get("/api/v1/workspaces?includeUnlisted=true", headers=public).json()
        }
        runtime = client.get(
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding",
            headers=agent,
            params={"bindingVersion": 1},
        )
        assert runtime.status_code == 200
        assert marker.read_text(encoding="utf-8") == "keep"
        intent = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=tauri,
            json={"selectedPath": str(root)},
        )
        assert intent.status_code == 201
        duplicate = client.post(
            "/api/v1/workspaces",
            headers=public,
            json={"kind": "linked", "workspaceIntentId": intent.json()["id"]},
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["details"]["existingWorkspaceId"] == workspace_id
        restored = client.patch(route, headers=public, json={"isListed": True}).json()
        assert restored["id"] == workspace_id
        assert restored["createdAt"] == created["createdAt"]
        assert restored["isListed"] is True
        rename = client.patch(route, headers=public, json={"name": "  新名称  "}).json()
        assert rename["name"] == "新名称"
        assert rename["primaryWorkspace"] == restored["primaryWorkspace"]
        for invalid in (" ", "名" * 121):
            assert client.patch(route, headers=public, json={"name": invalid}).status_code == 422
        assert client.patch(route, headers=public, json={"name": "名" * 120}).status_code == 200


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token="public-token-for-integration-tests",
        api_server_tauri_token="tauri-token-for-integration-tests",
        api_server_agent_token="agent-token-for-integration-tests",
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def _clear_workspaces(database_url: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM workspace_bindings"))
            connection.execute(text("DELETE FROM workspaces"))
    finally:
        engine.dispose()


def test_public_api_creates_a_managed_workspace_without_exposing_its_root(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspaces(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/workspaces",
            headers={"authorization": "Bearer public-token-for-integration-tests"},
            json={"kind": "managed", "name": "Bridge Study"},
        )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Bridge Study"
    assert body["primaryWorkspace"]["displayPath"] == "…/workspace"
    assert str(tmp_path) not in response.text
    assert "canonicalRootPrivate" not in response.text


def test_public_api_manages_catalog_detail_patch_and_archive(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspaces(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))
    headers = {"authorization": "Bearer public-token-for-integration-tests"}

    with TestClient(app) as client:
        first = client.post(
            "/api/v1/workspaces",
            headers=headers,
            json={"kind": "managed", "name": "Bridge Study"},
        )
        second = client.post(
            "/api/v1/workspaces",
            headers=headers,
            json={"kind": "managed", "name": "Plant Room"},
        )
        assert first.status_code == 201
        assert second.status_code == 201
        first_id = first.json()["id"]

        assert client.get("/api/v1/workspaces", headers=headers).status_code == 200
        assert client.get(f"/api/v1/workspaces/{first_id}", headers=headers).status_code == 200
        assert (
            client.patch(
                f"/api/v1/workspaces/{first_id}",
                headers=headers,
                json={"sortOrder": 5},
            ).status_code
            == 200
        )
        rename = client.patch(
            f"/api/v1/workspaces/{first_id}",
            headers=headers,
            json={"name": "Bridge Review"},
        )
        assert rename.status_code == 200
        assert rename.json()["name"] == "Bridge Review"

        catalog = client.get("/api/v1/workspaces", headers=headers)
        assert [workspace["name"] for workspace in catalog.json()] == [
            "Plant Room",
            "Bridge Review",
        ]

        archived = client.patch(
            f"/api/v1/workspaces/{first_id}",
            headers=headers,
            json={"archive": True},
        )
        assert archived.status_code == 200
        assert archived.json()["status"] == "archived"
        assert (
            client.patch(
                f"/api/v1/workspaces/{first_id}",
                headers=headers,
                json={"archive": True},
            ).status_code
            == 200
        )

        active_catalog = client.get("/api/v1/workspaces", headers=headers)
        assert [workspace["name"] for workspace in active_catalog.json()] == ["Plant Room"]
        full_catalog = client.get("/api/v1/workspaces?includeArchived=true", headers=headers)
        assert [workspace["name"] for workspace in full_catalog.json()] == [
            "Plant Room",
            "Bridge Review",
        ]

        archived_rename = client.patch(
            f"/api/v1/workspaces/{first_id}",
            headers=headers,
            json={"name": "Must fail"},
        )
        assert archived_rename.status_code == 409
        assert archived_rename.json()["error"]["category"] == "WORKSPACE_ARCHIVED"

        assert client.get(f"/api/v1/workspaces/{UUID(int=0)}", headers=headers).status_code == 404
        assert (
            client.post(
                "/api/v1/workspaces",
                headers=headers,
                json={"kind": "managed", "name": "Invalid", "unexpected": True},
            ).status_code
            == 422
        )
        assert client.get("/api/v1/workspaces").status_code == 401

    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            private_root = connection.execute(
                text(
                    "SELECT canonical_root_private FROM workspace_bindings "
                    "WHERE workspace_id = CAST(:workspace_id AS uuid)"
                ),
                {"workspace_id": first_id},
            ).scalar_one()
    finally:
        engine.dispose()

    assert first_id in private_root
    assert "Bridge Study" not in private_root
    assert Path(private_root).is_dir()
