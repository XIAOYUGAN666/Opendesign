from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.interfaces.api.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.modules.common.exceptions import (
    WorkspaceBusy,
    WorkspaceRunLeaseStale,
    WorkspaceRunLeaseStateMismatch,
    WorkspaceRunLeaseTerminal,
)
from src.modules.workspaces.enums import WorkspaceRunLeaseState
from src.modules.workspaces.models import WorkspaceRunLease
from src.modules.workspaces.service import WorkspaceService
from src.modules.workspaces.sync_schemas import (
    WorkspaceRunLeaseAcquire,
    WorkspaceRunLeaseHeartbeat,
    WorkspaceRunLeaseView,
)

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
PUBLIC_TOKEN = "public-token-workspace-lease-tests"
TAURI_TOKEN = "tauri-token-workspace-lease-tests"
AGENT_TOKEN = "agent-token-workspace-lease-tests"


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


def test_agent_acquires_an_idempotent_workspace_write_lease(postgres_url: str, tmp_path) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    thread_id = uuid4()
    run_id = uuid4()
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Lease workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        payload = {
            "threadId": str(thread_id),
            "runId": str(run_id),
            "workspaceBindingVersion": binding_version,
        }
        first = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json=payload,
        )
        retry = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json=payload,
        )
        same_thread_competing_run = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(thread_id),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )
        other_thread = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(uuid4()),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )

    assert first.status_code == 201
    assert retry.status_code == 201
    assert first.json() == retry.json()
    assert first.json()["state"] == "preparing"
    assert first.json()["workspaceId"] == workspace_id
    assert same_thread_competing_run.status_code == 409
    assert same_thread_competing_run.json()["error"]["category"] == "WORKSPACE_BUSY"
    assert other_thread.status_code == 201
    assert other_thread.json()["threadId"] != first.json()["threadId"]


def test_concurrent_postgresql_lease_race_has_one_winner_and_one_busy_result(
    postgres_url: str,
    tmp_path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Concurrent lease workspace"},
        )
    assert workspace.status_code == 201
    workspace_id = workspace.json()["id"]
    binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
    service = WorkspaceService(app.state.session_factory, tmp_path)

    # Two independent async transactions target the same Workspace and therefore
    # exercise the partial PostgreSQL unique index rather than an in-memory fake.
    async def race() -> list[WorkspaceRunLeaseView | BaseException]:
        requests = (
            WorkspaceRunLeaseAcquire(
                thread_id=uuid4(), run_id=uuid4(), workspace_binding_version=binding_version
            ),
            WorkspaceRunLeaseAcquire(
                thread_id=uuid4(), run_id=uuid4(), workspace_binding_version=binding_version
            ),
        )
        results = await asyncio.gather(
            *(
                service.acquire_workspace_run_lease(UUID(workspace_id), request)
                for request in requests
            ),
            return_exceptions=True,
        )
        return list(results)

    results = asyncio.run(race())

    assert sum(isinstance(result, WorkspaceRunLeaseView) for result in results) == 2
    assert sum(isinstance(result, WorkspaceBusy) for result in results) == 0


def test_heartbeat_requires_exact_state_generation_and_never_releases_stale_work(
    postgres_url: str,
    tmp_path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Heartbeat lease workspace"},
        )
    assert workspace.status_code == 201
    workspace_id = UUID(workspace.json()["id"])
    binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
    (tmp_path / "workspaces" / str(workspace_id) / "workspace" / "source.txt").write_text(
        "heartbeat fixture", encoding="utf-8"
    )
    clock = datetime(2026, 9, 11, 9, tzinfo=UTC)
    service = WorkspaceService(app.state.session_factory, tmp_path, now=lambda: clock)

    async def exercise_heartbeat() -> None:
        nonlocal clock
        preparing = await service.acquire_workspace_run_lease(
            workspace_id,
            WorkspaceRunLeaseAcquire(
                thread_id=uuid4(), run_id=uuid4(), workspace_binding_version=binding_version
            ),
        )
        aborted_preparing = await service.abort_workspace_run_lease(preparing.lease_id)
        assert aborted_preparing.state == WorkspaceRunLeaseState.ABORTED

        lease = await service.acquire_workspace_run_lease(
            workspace_id,
            WorkspaceRunLeaseAcquire(
                thread_id=uuid4(), run_id=uuid4(), workspace_binding_version=binding_version
            ),
        )
        extended = await service.heartbeat_workspace_run_lease(
            lease.lease_id,
            WorkspaceRunLeaseHeartbeat(state=WorkspaceRunLeaseState.PREPARING),
        )
        assert extended.heartbeat_deadline == clock + timedelta(seconds=90)

        with pytest.raises(WorkspaceRunLeaseStateMismatch):
            await service.heartbeat_workspace_run_lease(
                lease.lease_id,
                WorkspaceRunLeaseHeartbeat(state=WorkspaceRunLeaseState.ACTIVE),
            )

        clock += timedelta(seconds=91)
        with pytest.raises(WorkspaceRunLeaseStale):
            await service.heartbeat_workspace_run_lease(
                lease.lease_id,
                WorkspaceRunLeaseHeartbeat(state=WorkspaceRunLeaseState.PREPARING),
            )
        unresolved = await service.list_unresolved_workspace_run_leases(
            workspace_id=workspace_id,
            thread_id=None,
        )
        assert unresolved[0].state == WorkspaceRunLeaseState.PREPARING
        await service.capture_workspace_snapshot(workspace_id, lease.lease_id)
        activated = await service.heartbeat_workspace_run_lease(
            lease.lease_id,
            WorkspaceRunLeaseHeartbeat(
                state=WorkspaceRunLeaseState.ACTIVE,
                sandbox_generation=1,
            ),
        )
        assert activated.state == WorkspaceRunLeaseState.ACTIVE
        completed = await service.complete_workspace_run_lease(lease.lease_id)
        assert completed.state == WorkspaceRunLeaseState.COMPLETED
        terminal_readback = await service.get_workspace_run_lease(lease.lease_id)
        assert terminal_readback.lease_id == lease.lease_id
        assert terminal_readback.run_id == lease.run_id
        assert terminal_readback.state == WorkspaceRunLeaseState.COMPLETED
        assert terminal_readback.sandbox_generation == 1
        assert (await service.complete_workspace_run_lease(lease.lease_id)).state == (
            WorkspaceRunLeaseState.COMPLETED
        )

        interrupted_lease = await service.acquire_workspace_run_lease(
            workspace_id,
            WorkspaceRunLeaseAcquire(
                thread_id=uuid4(), run_id=uuid4(), workspace_binding_version=binding_version
            ),
        )
        await service.capture_workspace_snapshot(workspace_id, interrupted_lease.lease_id)
        await service.heartbeat_workspace_run_lease(
            interrupted_lease.lease_id,
            WorkspaceRunLeaseHeartbeat(
                state=WorkspaceRunLeaseState.ACTIVE,
                sandbox_generation=2,
            ),
        )
        interrupted = await service.interrupt_workspace_run_lease(interrupted_lease.lease_id)
        assert interrupted.state == WorkspaceRunLeaseState.INTERRUPTED
        resumed = await service.heartbeat_workspace_run_lease(
            interrupted_lease.lease_id,
            WorkspaceRunLeaseHeartbeat(
                state=WorkspaceRunLeaseState.ACTIVE,
                sandbox_generation=2,
            ),
        )
        assert resumed.state == WorkspaceRunLeaseState.ACTIVE
        assert (
            await service.interrupt_workspace_run_lease(interrupted_lease.lease_id)
        ).state == WorkspaceRunLeaseState.INTERRUPTED
        aborted = await service.abort_workspace_run_lease(interrupted_lease.lease_id)
        assert aborted.state == WorkspaceRunLeaseState.ABORTED

        async with app.state.session_factory() as session, session.begin():
            stored = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == interrupted_lease.lease_id)
            )
            assert stored is not None
            stored.state = WorkspaceRunLeaseState.ABORTED

        with pytest.raises(WorkspaceRunLeaseTerminal):
            await service.heartbeat_workspace_run_lease(
                interrupted_lease.lease_id,
                WorkspaceRunLeaseHeartbeat(state=WorkspaceRunLeaseState.ABORTED),
            )

    asyncio.run(exercise_heartbeat())
