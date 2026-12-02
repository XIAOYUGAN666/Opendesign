from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.infrastructure.config.settings import Settings
from src.interfaces.api.app_factory import create_app

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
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
            connection.execute(text("DELETE FROM workspace_folder_intents"))
            connection.execute(text("DELETE FROM workspace_bindings"))
            connection.execute(text("DELETE FROM workspaces"))
    finally:
        engine.dispose()


def _headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def _create_intent(client: TestClient, selected_path: Path) -> str:
    response = client.post(
        "/api/internal/v1/workspace-folder-intents",
        headers=_headers(TAURI_TOKEN),
        json={"selectedPath": str(selected_path)},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _create_linked_workspace(client: TestClient, selected_path: Path) -> dict[str, object]:
    response = client.post(
        "/api/v1/workspaces",
        headers=_headers(PUBLIC_TOKEN),
        json={"kind": "linked", "workspaceIntentId": _create_intent(client, selected_path)},
    )
    assert response.status_code == 201
    return response.json()


def test_relink_revokes_the_old_binding_and_refreshes_linked_workspace_availability(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspace_data(postgres_url)
    initial_root = tmp_path / "private-marker-2345" / "initial"
    replacement_root = tmp_path / "private-marker-2345" / "replacement"
    initial_root.mkdir(parents=True)
    replacement_root.mkdir()
    initial_sentinel = initial_root / "keep.txt"
    initial_sentinel.write_text("user data", encoding="utf-8")
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        linked = _create_linked_workspace(client, initial_root)
        workspace_id = str(linked["id"])
        old_binding_id = str(linked["primaryWorkspace"]["id"])
        replacement_intent_id = _create_intent(client, replacement_root)

        relinked = client.post(
            f"/api/v1/workspaces/{workspace_id}/relink",
            headers=_headers(PUBLIC_TOKEN),
            json={"workspaceIntentId": replacement_intent_id},
        )
        assert relinked.status_code == 200
        assert relinked.json()["primaryWorkspace"]["bindingVersion"] == 2
        assert relinked.json()["primaryWorkspace"]["displayPath"] == "…/replacement"
        assert str(initial_root) not in relinked.text
        assert initial_sentinel.read_text(encoding="utf-8") == "user data"

        replacement_root.rmdir()
        missing = client.get(f"/api/v1/workspaces/{workspace_id}", headers=_headers(PUBLIC_TOKEN))
        assert missing.status_code == 200
        assert missing.json()["status"] == "unavailable"
        assert missing.json()["primaryWorkspace"]["status"] == "missing"

        replacement_root.mkdir()
        restored = client.get(f"/api/v1/workspaces/{workspace_id}", headers=_headers(PUBLIC_TOKEN))
        assert restored.status_code == 200
        assert restored.json()["status"] == "active"
        assert restored.json()["primaryWorkspace"]["status"] == "active"

    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            bindings = connection.execute(
                text(
                    "SELECT id, status, binding_version FROM workspace_bindings "
                    "WHERE workspace_id = CAST(:workspace_id AS uuid) ORDER BY binding_version"
                ),
                {"workspace_id": workspace_id},
            ).all()
            current_binding_id = connection.execute(
                text(
                    "SELECT primary_workspace_binding_id FROM workspaces WHERE id = CAST(:workspace_id AS uuid)"
                ),
                {"workspace_id": workspace_id},
            ).scalar_one()
    finally:
        engine.dispose()

    assert str(bindings[0][0]) == old_binding_id
    assert bindings[0][1:] == ("revoked", 1)
    assert bindings[1][1:] == ("active", 2)
    assert str(current_binding_id) == str(bindings[1][0])


def test_relink_recovers_an_unavailable_managed_workspace_as_a_linked_workspace(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspace_data(postgres_url)
    replacement_root = tmp_path / "private-marker-9021" / "replacement"
    replacement_root.mkdir(parents=True)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        managed = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "managed", "name": "Recoverable managed workspace"},
        )
        assert managed.status_code == 201
        workspace_id = managed.json()["id"]
        old_binding_id = managed.json()["primaryWorkspace"]["id"]
        managed_root = tmp_path / "workspaces" / workspace_id / "workspace"
        assert managed_root.is_dir()
        managed_root.rmdir()

        unavailable = client.get(
            f"/api/v1/workspaces/{workspace_id}", headers=_headers(PUBLIC_TOKEN)
        )
        assert unavailable.status_code == 200
        assert unavailable.json()["status"] == "unavailable"
        assert unavailable.json()["primaryWorkspace"]["status"] == "missing"

        replacement_intent_id = _create_intent(client, replacement_root)
        relinked = client.post(
            f"/api/v1/workspaces/{workspace_id}/relink",
            headers=_headers(PUBLIC_TOKEN),
            json={"workspaceIntentId": replacement_intent_id},
        )

        assert relinked.status_code == 200
        assert relinked.json()["id"] == workspace_id
        assert relinked.json()["kind"] == "linked"
        assert relinked.json()["status"] == "active"
        assert relinked.json()["primaryWorkspace"]["kind"] == "linked"
        assert relinked.json()["primaryWorkspace"]["bindingVersion"] == 2
        assert relinked.json()["primaryWorkspace"]["displayPath"] == "…/replacement"

    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            bindings = connection.execute(
                text(
                    "SELECT id, kind, status, binding_version FROM workspace_bindings "
                    "WHERE workspace_id = CAST(:workspace_id AS uuid) ORDER BY binding_version"
                ),
                {"workspace_id": workspace_id},
            ).all()
            workspace_kind = connection.execute(
                text("SELECT kind FROM workspaces WHERE id = CAST(:workspace_id AS uuid)"),
                {"workspace_id": workspace_id},
            ).scalar_one()
    finally:
        engine.dispose()

    assert str(bindings[0][0]) == old_binding_id
    assert bindings[0][1:] == ("managed", "revoked", 1)
    assert bindings[1][1:] == ("linked", "active", 2)
    assert workspace_kind == "linked"


def test_relink_rejects_managed_archived_and_duplicate_roots_without_consuming_the_intent(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspace_data(postgres_url)
    primary_root = tmp_path / "private-marker-7568" / "primary"
    duplicate_root = tmp_path / "private-marker-7568" / "duplicate"
    managed_candidate_root = tmp_path / "private-marker-7568" / "managed-candidate"
    archived_candidate_root = tmp_path / "private-marker-7568" / "archived-candidate"
    for root in (primary_root, duplicate_root, managed_candidate_root, archived_candidate_root):
        root.mkdir(parents=True, exist_ok=True)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        linked = _create_linked_workspace(client, primary_root)
        duplicate_workspace = _create_linked_workspace(client, duplicate_root)
        duplicate_intent_id = _create_intent(client, duplicate_root)

        duplicate = client.post(
            f"/api/v1/workspaces/{linked['id']}/relink",
            headers=_headers(PUBLIC_TOKEN),
            json={"workspaceIntentId": duplicate_intent_id},
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["category"] == "WORKSPACE_ROOT_ALREADY_BOUND"
        assert duplicate.json()["error"]["details"] == {
            "existingWorkspaceId": duplicate_workspace["id"]
        }

        managed = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "managed", "name": "Managed"},
        )
        managed_intent_id = _create_intent(client, managed_candidate_root)
        managed_relink = client.post(
            f"/api/v1/workspaces/{managed.json()['id']}/relink",
            headers=_headers(PUBLIC_TOKEN),
            json={"workspaceIntentId": managed_intent_id},
        )
        assert managed_relink.status_code == 409
        assert managed_relink.json()["error"]["category"] == "WORKSPACE_KIND_MISMATCH"

        archived_intent_id = _create_intent(client, archived_candidate_root)
        archived = client.patch(
            f"/api/v1/workspaces/{linked['id']}",
            headers=_headers(PUBLIC_TOKEN),
            json={"archive": True},
        )
        assert archived.status_code == 200
        archived_relink = client.post(
            f"/api/v1/workspaces/{linked['id']}/relink",
            headers=_headers(PUBLIC_TOKEN),
            json={"workspaceIntentId": archived_intent_id},
        )
        assert archived_relink.status_code == 409
        assert archived_relink.json()["error"]["category"] == "WORKSPACE_ARCHIVED"

    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            consumed_at = connection.execute(
                text(
                    "SELECT consumed_at FROM workspace_folder_intents WHERE id = CAST(:intent_id AS uuid)"
                ),
                {"intent_id": duplicate_intent_id},
            ).scalar_one()
    finally:
        engine.dispose()

    assert consumed_at is None
