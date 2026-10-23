from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.modules.workspaces.models import WorkspaceRunLease, WorkspaceSnapshot, WorkspaceTask

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-task-tests"
AGENT_TOKEN = "agent-token-workspace-task-tests"


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token=PUBLIC_TOKEN,
        api_server_tauri_token="tauri-token-workspace-task-tests",
        api_server_agent_token=AGENT_TOKEN,
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def test_workspace_tasks_are_idempotent_per_thread_and_never_capture_on_open(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace_response = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Conversation task workspace"},
        )
        assert workspace_response.status_code == 201
        workspace = workspace_response.json()
        workspace_id = workspace["id"]
        binding_version = workspace["primaryWorkspace"]["bindingVersion"]
        url = f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks"
        headers = {"authorization": f"Bearer {AGENT_TOKEN}"}

        thread_id = uuid4()
        payload = {
            "threadId": str(thread_id),
            "workspaceBindingVersion": binding_version,
        }
        first = client.post(url, headers=headers, json=payload)
        retry = client.post(url, headers=headers, json=payload)
        other_thread = client.post(
            url,
            headers=headers,
            json={
                "threadId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )
        stale_binding = client.post(
            url,
            headers=headers,
            json={
                "threadId": str(uuid4()),
                "workspaceBindingVersion": binding_version + 1,
            },
        )
        assert first.status_code == retry.status_code == other_thread.status_code == 201
        assert stale_binding.status_code == 409
        assert stale_binding.json()["error"]["category"] == "WORKSPACE_BINDING_CHANGED"

        first_body = first.json()
        retry_body = retry.json()
        other_body = other_thread.json()
        read_back = client.get(
            f"/api/internal/v1/workspace-tasks/{first_body['taskId']}",
            headers=headers,
        )
        assert read_back.status_code == 200
        assert read_back.json()["taskId"] == first_body["taskId"]
        assert first_body["taskId"] == retry_body["taskId"]
        assert first_body["taskId"] != other_body["taskId"]
        assert first_body["threadId"] == str(thread_id)
        assert first_body["baseSnapshotId"] is None
        assert first_body["workspaceRevision"] is None
        assert first_body["manifestDigest"] is None
        assert first_body["overlayVersion"] == 0
        assert "blobKey" not in first_body
        assert "canonicalRoot" not in first_body
        assert "/workspace-tasks" not in client.get("/openapi.json").text

    async def workspace_record_counts() -> tuple[int, int]:
        async with app.state.session_factory() as session:
            tasks = await session.scalar(
                select(func.count())
                .select_from(WorkspaceTask)
                .where(WorkspaceTask.workspace_id == UUID(workspace_id))
            )
            leases = await session.scalar(
                select(func.count())
                .select_from(WorkspaceRunLease)
                .where(WorkspaceRunLease.workspace_id == UUID(workspace_id))
            )
            snapshots = await session.scalar(
                select(func.count())
                .select_from(WorkspaceSnapshot)
                .where(WorkspaceSnapshot.workspace_id == UUID(workspace_id))
            )
            counts = int(tasks or 0), int(leases or 0) + int(snapshots or 0)
        await app.state.session_factory.kw["bind"].dispose()
        return counts

    task_count, execution_record_count = asyncio.run(workspace_record_counts())
    assert task_count == 2
    assert execution_record_count == 0
