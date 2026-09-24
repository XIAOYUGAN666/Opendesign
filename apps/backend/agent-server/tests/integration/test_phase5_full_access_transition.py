from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.permission_profile.composition import (
    create_application_permission_profile_composition,
)
from app.permission_profile.repository import PermissionProfileError, PermissionProfileRepository
from app.project_runtime.permission_transition import ProjectRuntimeProfileTransitionPort
from app.project_runtime.sandbox.repository import SandboxStoreRepository


class FakeApi:
    def __init__(self) -> None:
        self.leases: tuple[object, ...] = ()
        self.calls = 0

    async def list_unresolved_workspace_run_leases(self) -> tuple[object, ...]:
        self.calls += 1
        return self.leases


@dataclass(frozen=True, slots=True)
class Lease:
    project_id: UUID
    state: str


class FakeLifecycle:
    def __init__(self, *, failure: bool = False) -> None:
        self.failure = failure
        self.killed: list[int] = []

    async def kill(self, record):
        self.killed.append(record.generation)
        if self.failure:
            raise RuntimeError("provider cleanup ambiguity")
        disposing = await self.repository.mark_cleanup_required(record)
        return await self.repository.mark_killed(disposing)


async def _active_mapping(repository: SandboxStoreRepository, project_id: UUID) -> None:
    thread_id = uuid4()
    reserved = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=1,
        template_id="workspace-tools-v1",
        template_fingerprint="4" * 64,
        expected=None,
    )
    await repository.activate_generation(reserved, sandbox_id="private-provider-id")


@pytest.mark.asyncio
async def test_active_ticket_linearizes_before_transition_without_remote_cleanup() -> None:
    store = InMemoryStore()
    composition = create_application_permission_profile_composition()
    api = FakeApi()
    sandbox_repository = SandboxStoreRepository(store)
    lifecycle = FakeLifecycle()
    lifecycle.repository = sandbox_repository
    service = composition.service(
        PermissionProfileRepository(store),
        ProjectRuntimeProfileTransitionPort(
            api=api, repository=sandbox_repository, lifecycle=lifecycle
        ),
    )
    current = await service.get_or_initialize()
    ticket = await composition.coordinator.admit(uuid4(), current)

    with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_BUSY"):
        await service.update("full_access", current.revision)

    snapshot = await service.get_snapshot()
    assert snapshot.record == current
    assert snapshot.transition.state == "ready"
    assert lifecycle.killed == []
    await composition.coordinator.release(ticket)


@pytest.mark.asyncio
async def test_transition_closes_admission_then_rotates_idle_generation_before_commit() -> None:
    store = InMemoryStore()
    composition = create_application_permission_profile_composition()
    api = FakeApi()
    sandbox_repository = SandboxStoreRepository(store)
    await _active_mapping(sandbox_repository, uuid4())
    lifecycle = FakeLifecycle()
    lifecycle.repository = sandbox_repository
    service = composition.service(
        PermissionProfileRepository(store),
        ProjectRuntimeProfileTransitionPort(
            api=api, repository=sandbox_repository, lifecycle=lifecycle
        ),
    )
    current = await service.get_or_initialize()

    updated = await service.update("full_access", current.revision)

    assert updated.profile == "full_access"
    assert updated.revision == current.revision + 1
    assert lifecycle.killed == [1]
    assert (await service.get_snapshot()).transition.state == "ready"


@pytest.mark.asyncio
async def test_cleanup_ambiguity_keeps_full_authority_and_closes_admission_for_retry() -> None:
    store = InMemoryStore()
    composition = create_application_permission_profile_composition()
    api = FakeApi()
    sandbox_repository = SandboxStoreRepository(store)
    lifecycle = FakeLifecycle(failure=True)
    lifecycle.repository = sandbox_repository
    service = composition.service(
        PermissionProfileRepository(store),
        ProjectRuntimeProfileTransitionPort(
            api=api, repository=sandbox_repository, lifecycle=lifecycle
        ),
    )
    current = await service.get_or_initialize()
    full = await service.update("full_access", current.revision)
    await _active_mapping(sandbox_repository, uuid4())

    with pytest.raises(PermissionProfileError, match="SANDBOX_CLEANUP_REQUIRED"):
        await service.reset(full.revision)

    snapshot = await service.get_snapshot()
    assert snapshot.record == full
    assert snapshot.transition.state == "recovery_required"
    assert snapshot.transition.target_profile == "ask_user"
    assert snapshot.transition.error_category == "SANDBOX_CLEANUP_REQUIRED"
