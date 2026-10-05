from __future__ import annotations

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import configure_windows_asyncio_policy, create_app
from src.infrastructure.config.settings import Settings
from src.infrastructure.database.session import create_session_factory
from src.modules.common.exceptions import WorkspaceIntentConsumed
from src.modules.workspaces.schemas import WorkspaceCreate
from src.modules.workspaces.service import WorkspaceService

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-for-integration-tests"
TAURI_TOKEN = "tauri-token-for-integration-tests"
AGENT_TOKEN = "agent-token-for-integration-tests"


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


def _clear_workspace_data(database_url: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM workspace_apply_journal_steps"))
            connection.execute(text("DELETE FROM workspace_apply_journals"))
            connection.execute(text("DELETE FROM workspace_changes"))
            connection.execute(text("DELETE FROM workspace_changesets"))
            connection.execute(text("DELETE FROM workspace_run_leases"))
            connection.execute(text("DELETE FROM workspace_snapshot_entries"))
            connection.execute(text("DELETE FROM workspace_snapshots"))
            connection.execute(text("DELETE FROM workspace_folder_intents"))
            connection.execute(text("DELETE FROM workspace_bindings"))
            connection.execute(text("DELETE FROM workspaces"))
    finally:
        engine.dispose()


def _headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def test_internal_folder_intent_requires_tauri_principal_and_never_exposes_path(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspace_data(postgres_url)
    selected_path = tmp_path / "private-marker-3478" / "bridge-study"
    selected_path.mkdir(parents=True)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        denied = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=_headers(PUBLIC_TOKEN),
            json={"selectedPath": str(selected_path)},
        )
        missing = client.post(
            "/api/internal/v1/workspace-folder-intents",
            json={"selectedPath": str(selected_path)},
        )
        wrong = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=_headers("wrong-token"),
            json={"selectedPath": str(selected_path)},
        )
        created = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=_headers(TAURI_TOKEN),
            json={"selectedPath": str(selected_path)},
        )

    assert denied.status_code == 403
    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert created.status_code == 201
    assert set(created.json()) == {"id", "displayName", "displayPath", "expiresAt"}
    assert created.json()["displayPath"] == "…/bridge-study"
    assert str(selected_path) not in created.text
    assert "selectedPath" not in app.openapi()


def test_linked_create_consumes_one_safe_intent_without_touching_the_user_folder(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspace_data(postgres_url)
    selected_path = tmp_path / "private-marker-7931" / "bridge-study"
    selected_path.mkdir(parents=True)
    sentinel = selected_path / "keep.txt"
    sentinel.write_text("user data", encoding="utf-8")
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        intent = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=_headers(TAURI_TOKEN),
            json={"selectedPath": str(selected_path)},
        )
        assert intent.status_code == 201

        linked = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "linked", "workspaceIntentId": intent.json()["id"]},
        )
        assert linked.status_code == 201
        assert linked.json()["name"] == "bridge-study"
        assert str(selected_path) not in linked.text
        assert sentinel.read_text(encoding="utf-8") == "user data"

        consumed = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "linked", "workspaceIntentId": intent.json()["id"]},
        )
        assert consumed.status_code == 409
        assert consumed.json()["error"]["category"] == "WORKSPACE_INTENT_CONSUMED"

        duplicate_intent = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=_headers(TAURI_TOKEN),
            json={"selectedPath": str(selected_path)},
        )
        duplicate = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "linked", "workspaceIntentId": duplicate_intent.json()["id"]},
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["category"] == "WORKSPACE_ROOT_ALREADY_BOUND"
        assert duplicate.json()["error"]["details"] == {"existingWorkspaceId": linked.json()["id"]}
        assert str(selected_path) not in duplicate.text

        override_path = tmp_path / "private-marker-7931" / "foundation-model"
        override_path.mkdir()
        override_intent = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=_headers(TAURI_TOKEN),
            json={"selectedPath": str(override_path)},
        )
        overridden = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={
                "kind": "linked",
                "name": "Foundation analysis",
                "workspaceIntentId": override_intent.json()["id"],
            },
        )
        assert overridden.status_code == 201
        assert overridden.json()["name"] == "Foundation analysis"


def test_one_intent_can_create_only_one_linked_workspace_under_real_postgresql_concurrency(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspace_data(postgres_url)
    selected_path = tmp_path / "private-marker-4469" / "bridge-study"
    selected_path.mkdir(parents=True)
    settings = _settings(postgres_url, tmp_path)

    async def create_concurrently() -> tuple[object, object]:
        service = WorkspaceService(create_session_factory(settings), tmp_path)
        intent = await service.create_workspace_intent(str(selected_path))
        request = WorkspaceCreate(kind="linked", workspace_intent_id=intent.id)
        return await asyncio.gather(
            service.create_linked(request),
            service.create_linked(request),
            return_exceptions=True,
        )

    configure_windows_asyncio_policy()
    first_result, second_result = asyncio.run(create_concurrently())
    results = (first_result, second_result)

    assert sum(not isinstance(result, Exception) for result in results) == 1
    assert sum(isinstance(result, WorkspaceIntentConsumed) for result in results) == 1
