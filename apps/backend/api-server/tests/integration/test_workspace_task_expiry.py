from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, update

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.infrastructure.database.session import create_session_factory
from src.modules.workspaces.filesystem.blob_store import BlobStore, BlobStoreError
from src.modules.workspaces.filesystem.task_expiry import WorkspaceTaskExpiry
from src.modules.workspaces.models import WorkspaceTask, WorkspaceTaskOverlayEntry

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-task-expiry-tests"
TAURI_TOKEN = "tauri-token-workspace-task-expiry-tests"
AGENT_TOKEN = "agent-token-workspace-task-expiry-tests"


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


def test_expiry_deletes_only_inactive_task_owned_overlay_data(
    postgres_url: str,
    tmp_path: Path,
    monkeypatch,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Task expiry workspace"},
        )
        assert workspace.status_code == 201, workspace.text
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        source = workspace_root / "source.txt"
        source.write_bytes(b"authoritative local file")
        auth = {"authorization": f"Bearer {AGENT_TOKEN}"}
        expired_task = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
            headers=auth,
            json={"threadId": str(uuid4()), "workspaceBindingVersion": binding_version},
        )
        active_thread = str(uuid4())
        active_task = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
            headers=auth,
            json={"threadId": active_thread, "workspaceBindingVersion": binding_version},
        )
        active_lease = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": active_thread,
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )
        assert (
            expired_task.status_code == active_task.status_code == active_lease.status_code == 201
        )
        expired_task_id = expired_task.json()["taskId"]
        active_task_id = active_task.json()["taskId"]
        entry_id = uuid4()
        active_blob_id = uuid4()
        blob_store = BlobStore(tmp_path)
        expired_key = BlobStore.task_overlay_entry_key(UUID(expired_task_id), entry_id)
        active_key = BlobStore.task_overlay_entry_key(UUID(active_task_id), active_blob_id)
        expired_blob = blob_store.stage_stream(expired_key, (b"expired draft",), max_bytes=1024)
        active_blob = blob_store.stage_stream(active_key, (b"active private data",), max_bytes=1024)
        blob_store.promote(expired_blob)
        blob_store.promote(active_blob)
        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    WorkspaceTaskOverlayEntry.__table__.insert().values(
                        id=entry_id,
                        task_id=expired_task_id,
                        relative_path="draft.txt",
                        casefolded_path_key="draft.txt",
                        change_kind="add",
                        baseline_sha256=None,
                        result_sha256=sha256(b"expired draft").hexdigest(),
                        result_size_bytes=len(b"expired draft"),
                        blob_key=expired_key,
                    )
                )
                connection.execute(
                    update(WorkspaceTask)
                    .where(WorkspaceTask.id.in_([expired_task_id, active_task_id]))
                    .values(
                        created_at=datetime.now(UTC) - timedelta(days=2),
                        expires_at=datetime.now(UTC) - timedelta(days=1),
                    )
                )
        finally:
            engine.dispose()
        expired_response = client.get(
            f"/api/internal/v1/workspace-tasks/{expired_task_id}", headers=auth
        )

    assert expired_response.status_code == 410

    session_factory = create_session_factory(_settings(postgres_url, tmp_path))
    expiry = WorkspaceTaskExpiry(session_factory, tmp_path)

    def fail_cleanup(_store: BlobStore, _prefix: str) -> None:
        raise BlobStoreError("private blob cleanup failed")

    monkeypatch.setattr(BlobStore, "cleanup_prefix", fail_cleanup)

    async def expire_and_dispose() -> int:
        removed = await expiry.expire_batch(limit=64)
        database_engine = session_factory.kw["bind"]
        await database_engine.dispose()
        return removed

    assert asyncio.run(expire_and_dispose()) == 0
    sync_engine = create_engine(postgres_url)
    try:
        with sync_engine.connect() as connection:
            retained_for_retry = connection.scalar(
                select(WorkspaceTask.id).where(WorkspaceTask.id == expired_task_id)
            )
            cleared_entry = connection.scalar(
                select(WorkspaceTaskOverlayEntry.id).where(
                    WorkspaceTaskOverlayEntry.task_id == expired_task_id
                )
            )
    finally:
        sync_engine.dispose()
    assert retained_for_retry is not None
    assert cleared_entry is None
    assert blob_store.exists(expired_key)

    monkeypatch.undo()
    assert asyncio.run(expire_and_dispose()) == 1
    assert not blob_store.exists(expired_key)
    assert blob_store.exists(active_key)
    assert source.read_bytes() == b"authoritative local file"

    sync_engine = create_engine(postgres_url)
    try:
        with sync_engine.connect() as connection:
            remaining = connection.scalar(
                select(WorkspaceTask.id).where(WorkspaceTask.id == active_task_id)
            )
            deleted = connection.scalar(
                select(WorkspaceTask.id).where(WorkspaceTask.id == expired_task_id)
            )
    finally:
        sync_engine.dispose()
    assert remaining is not None
    assert deleted is None
