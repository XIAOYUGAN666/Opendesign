from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from tests.support.sandbox import active_generation

from app.workspace_runtime.api_server_client import UnresolvedWorkspaceLease
from app.workspace_runtime.recovery import WorkspaceRuntimeRecoveryService
from app.workspace_runtime.sandbox.repository import SandboxStoreRepository


def _lease(
    *,
    workspace_id: UUID,
    lease_id: UUID,
    thread_id: UUID,
    generation: int | None,
    state: str,
    snapshot_id: UUID | None = None,
    changeset_state: str | None = None,
) -> UnresolvedWorkspaceLease:
    return UnresolvedWorkspaceLease.model_validate(
        {
            "schemaVersion": 1,
            "leaseId": str(lease_id),
            "workspaceId": str(workspace_id),
            "threadId": str(thread_id),
            "workspaceBindingVersion": 1,
            "state": state,
            "heartbeatDeadline": None,
            "snapshotId": str(snapshot_id) if snapshot_id else None,
            "sandboxGeneration": generation,
            "changeSetId": None,
            "changeSetState": changeset_state,
        }
    )


class FakeApi:
    def __init__(self, leases: list[UnresolvedWorkspaceLease]) -> None:
        self.leases = leases
        self.interrupted: list[UUID] = []
        self.aborted: list[UUID] = []

    async def list_unresolved_workspace_run_leases(
        self, *, workspace_id=None, thread_id=None
    ):
        return tuple(
            lease
            for lease in self.leases
            if (workspace_id is None or lease.workspace_id == workspace_id)
            and (thread_id is None or lease.thread_id == thread_id)
        )

    async def interrupt_workspace_run_lease(self, lease_id: UUID) -> None:
        self.interrupted.append(lease_id)

    async def abort_workspace_run_lease(self, lease_id: UUID) -> None:
        self.aborted.append(lease_id)


class FakeLifecycle:
    def __init__(self, repository: SandboxStoreRepository) -> None:
        self.repository = repository
        self.killed: list[int] = []

    async def kill(self, record):
        self.killed.append(record.generation)
        cleanup = await self.repository.mark_cleanup_required(record)
        return await self.repository.mark_killed(cleanup)


@dataclass
class FakeRecoveredSession:
    finish_calls: int = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def finish(self) -> None:
        self.finish_calls += 1


@pytest.mark.asyncio
async def test_reconcile_interrupts_an_exact_running_generation_without_resuming_it() -> (
    None
):
    workspace_id, lease_id, thread_id = uuid4(), uuid4(), uuid4()
    repository = SandboxStoreRepository(InMemoryStore())
    record = await active_generation(
        repository,
        workspace_id=workspace_id,
        workspace_binding_version=1,
        sandbox_id="private-exact-id",
        lease_id=lease_id,
        thread_id=thread_id,
        expected=None,
        template_id="workspace-tools-v1",
        template_fingerprint="1" * 64,
    )
    api = FakeApi(
        [
            _lease(
                workspace_id=workspace_id,
                lease_id=lease_id,
                thread_id=thread_id,
                generation=1,
                state="active",
                snapshot_id=uuid4(),
            )
        ]
    )
    lifecycle = FakeLifecycle(repository)
    service = WorkspaceRuntimeRecoveryService(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        synchronizer=object(),
        cleanup_available=True,
    )

    await service.reconcile()

    current = await repository.get(workspace_id, thread_id)
    assert current is not None and current.state == "idle"
    assert current.generation == record.generation
    assert api.interrupted == [lease_id]
    assert lifecycle.killed == []
    assert (
        await service.inspect(workspace_id, 1, thread_id)
    ).reason == "SANDBOX_RECOVERY_REQUIRED"


@pytest.mark.asyncio
async def test_reconcile_kills_only_a_provably_orphaned_generation_by_cas() -> None:
    workspace_id = uuid4()
    repository = SandboxStoreRepository(InMemoryStore())
    await active_generation(
        repository,
        workspace_id=workspace_id,
        workspace_binding_version=1,
        sandbox_id="private-orphan-id",
        lease_id=uuid4(),
        thread_id=uuid4(),
        expected=None,
        template_id="workspace-tools-v1",
        template_fingerprint="1" * 64,
    )
    lifecycle = FakeLifecycle(repository)
    service = WorkspaceRuntimeRecoveryService(
        api=FakeApi([]),
        repository=repository,
        lifecycle=lifecycle,
        synchronizer=object(),
        cleanup_available=True,
    )

    await service.reconcile()

    current = await repository.get(
        workspace_id, (await repository.list_records())[0].thread_id
    )
    assert current is not None and current.state == "disposed"
    assert lifecycle.killed == [1]
    assert (await service.inspect(workspace_id, 1)).reason is None


@pytest.mark.asyncio
async def test_explicit_recovery_reconnects_and_finishes_only_the_exact_interrupted_session() -> (
    None
):
    workspace_id, lease_id, thread_id, snapshot_id = uuid4(), uuid4(), uuid4(), uuid4()
    repository = SandboxStoreRepository(InMemoryStore())
    running = await active_generation(
        repository,
        workspace_id=workspace_id,
        workspace_binding_version=1,
        sandbox_id="private-recover-id",
        lease_id=lease_id,
        thread_id=thread_id,
        expected=None,
        template_id="workspace-tools-v1",
        template_fingerprint="1" * 64,
    )
    await repository.mark_idle(running, keep_lease=True)
    api = FakeApi(
        [
            _lease(
                workspace_id=workspace_id,
                lease_id=lease_id,
                thread_id=thread_id,
                generation=1,
                state="interrupted",
                snapshot_id=snapshot_id,
            )
        ]
    )
    recovered = FakeRecoveredSession()
    reconnect_calls: list[dict[str, object]] = []

    async def reconnect(**kwargs):
        reconnect_calls.append(kwargs)
        return recovered

    service = WorkspaceRuntimeRecoveryService(
        api=api,
        repository=repository,
        lifecycle=FakeLifecycle(repository),
        synchronizer=object(),
        cleanup_available=True,
        reconnect_session=reconnect,
    )

    await service.recover(workspace_id, 1)

    assert len(reconnect_calls) == 1
    assert reconnect_calls[0]["record"].generation == 1
    assert reconnect_calls[0]["snapshot"].snapshot_id == snapshot_id
    assert recovered.finish_calls == 1


@pytest.mark.asyncio
async def test_lost_session_can_be_explicitly_abandoned_without_creating_a_generation() -> (
    None
):
    workspace_id, lease_id, thread_id = uuid4(), uuid4(), uuid4()
    api = FakeApi(
        [
            _lease(
                workspace_id=workspace_id,
                lease_id=lease_id,
                thread_id=thread_id,
                generation=1,
                state="interrupted",
                snapshot_id=uuid4(),
            )
        ]
    )
    repository = SandboxStoreRepository(InMemoryStore())
    lifecycle = FakeLifecycle(repository)
    service = WorkspaceRuntimeRecoveryService(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        synchronizer=object(),
        cleanup_available=True,
    )

    assert (
        await service.inspect(workspace_id, 1, thread_id)
    ).reason == "SANDBOX_SESSION_LOST"
    await service.abandon(workspace_id, 1)

    assert api.aborted == [lease_id]
    assert lifecycle.killed == []
