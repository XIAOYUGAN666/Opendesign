from __future__ import annotations

from pathlib import Path
from uuid import UUID

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _migration_config(database_url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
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


def _clear_projects(database_url: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM workspace_bindings"))
            connection.execute(text("DELETE FROM projects"))
    finally:
        engine.dispose()


def test_public_api_creates_a_managed_project_without_exposing_its_root(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_projects(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/projects",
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
    _clear_projects(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))
    headers = {"authorization": "Bearer public-token-for-integration-tests"}

    with TestClient(app) as client:
        first = client.post(
            "/api/v1/projects",
            headers=headers,
            json={"kind": "managed", "name": "Bridge Study"},
        )
        second = client.post(
            "/api/v1/projects",
            headers=headers,
            json={"kind": "managed", "name": "Plant Room"},
        )
        assert first.status_code == 201
        assert second.status_code == 201
        first_id = first.json()["id"]

        assert client.get("/api/v1/projects", headers=headers).status_code == 200
        assert client.get(f"/api/v1/projects/{first_id}", headers=headers).status_code == 200
        assert (
            client.patch(
                f"/api/v1/projects/{first_id}",
                headers=headers,
                json={"sortOrder": 5},
            ).status_code
            == 200
        )
        rename = client.patch(
            f"/api/v1/projects/{first_id}",
            headers=headers,
            json={"name": "Bridge Review"},
        )
        assert rename.status_code == 200
        assert rename.json()["name"] == "Bridge Review"

        catalog = client.get("/api/v1/projects", headers=headers)
        assert [project["name"] for project in catalog.json()] == ["Plant Room", "Bridge Review"]

        archived = client.patch(
            f"/api/v1/projects/{first_id}",
            headers=headers,
            json={"archive": True},
        )
        assert archived.status_code == 200
        assert archived.json()["status"] == "archived"
        assert (
            client.patch(
                f"/api/v1/projects/{first_id}",
                headers=headers,
                json={"archive": True},
            ).status_code
            == 200
        )

        active_catalog = client.get("/api/v1/projects", headers=headers)
        assert [project["name"] for project in active_catalog.json()] == ["Plant Room"]
        full_catalog = client.get("/api/v1/projects?includeArchived=true", headers=headers)
        assert [project["name"] for project in full_catalog.json()] == [
            "Plant Room",
            "Bridge Review",
        ]

        archived_rename = client.patch(
            f"/api/v1/projects/{first_id}",
            headers=headers,
            json={"name": "Must fail"},
        )
        assert archived_rename.status_code == 409
        assert archived_rename.json()["error"]["category"] == "PROJECT_ARCHIVED"

        assert client.get(f"/api/v1/projects/{UUID(int=0)}", headers=headers).status_code == 404
        assert (
            client.post(
                "/api/v1/projects",
                headers=headers,
                json={"kind": "managed", "name": "Invalid", "unexpected": True},
            ).status_code
            == 422
        )
        assert client.get("/api/v1/projects").status_code == 401

    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            private_root = connection.execute(
                text(
                    "SELECT canonical_root_private FROM workspace_bindings "
                    "WHERE project_id = CAST(:project_id AS uuid)"
                ),
                {"project_id": first_id},
            ).scalar_one()
    finally:
        engine.dispose()

    assert first_id in private_root
    assert "Bridge Study" not in private_root
    assert Path(private_root).is_dir()
