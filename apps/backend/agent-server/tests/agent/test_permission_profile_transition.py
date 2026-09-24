from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.permission_profile.repository import PermissionProfileError
from app.project_runtime.permission_transition import ProjectRuntimeProfileTransitionPort
from app.project_runtime.sandbox.repository import SandboxStoreRepository


@dataclass(frozen=True, slots=True)
class Lease:
    project_id: UUID
    state: str
    lease_id: UUID = field(default_factory=uuid4)
    thread_id: UUID = field(default_factory=uuid4)
    workspace_binding_version: int = 1
    sandbox_generation: int | None = 1
    changeset_id: UUID | None = None


class Api:
    def __init__(self, leases: tuple[Lease, ...] = ()) -> None:
        self.leases = leases
        self.calls = 0

    async def list_unresolved_workspace_run_leases(self) -> tuple[Lease, ...]:
        self.calls += 1
        return self.leases


class Lifecycle:
    def __init__(self, failure: str | None = None) -> None:
        self.failure = failure
        self.killed: list[int] = []

    async def kill(self, record):
        self.killed.append(record.generation)
        if self.failure is not None:
            raise RuntimeError(self.failure)
        disposing = await self.repository.mark_cleanup_required(record)
        return await self.repository.mark_killed(disposing)


async def _record(
    repository: SandboxStoreRepository,
    *,
    project_id: UUID,
    lease_id: UUID | None = None,
    thread_id: UUID | None = None,
):
    reserved = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=lease_id or uuid4(),
        thread_id=thread_id or uuid4(),
        network_mode="offline",
        permission_profile_revision=1,
        template_id="workspace-tools-v1",
        template_fingerprint="f" * 64,
        expected=None,
    )
    return await repository.activate_generation(reserved, sandbox_id="provider-private-id")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "state", ["preparing", "active", "staging", "applying", "recovery_required"]
)
async def test_transition_returns_busy_before_mapping_cleanup_for_a_blocking_lease(
    state: str,
) -> None:
    """Killing a sandbox while its Workspace lease is live or unresolved would discard work."""

    repository = SandboxStoreRepository(InMemoryStore())
    project_id = uuid4()
    record = await _record(repository, project_id=project_id)
    lifecycle = Lifecycle()
    lifecycle.repository = repository
    port = ProjectRuntimeProfileTransitionPort(
        api=Api((Lease(project_id, state),)),
        repository=repository,
        lifecycle=lifecycle,
    )

    with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_BUSY"):
        await port.prepare("ask_user", "full_access")

    assert lifecycle.killed == []
    assert await repository.get(project_id, record.thread_id) == record


@pytest.mark.asyncio
async def test_transition_preserves_an_exact_interrupted_generation_for_later_recovery() -> None:
    """A stopped offline run is not active and must not lose its recoverable sandbox."""

    repository = SandboxStoreRepository(InMemoryStore())
    project_id, lease_id, thread_id = uuid4(), uuid4(), uuid4()
    running = await _record(
        repository,
        project_id=project_id,
        lease_id=lease_id,
        thread_id=thread_id,
    )
    interrupted = await repository.transition(running, state="interrupted")
    lifecycle = Lifecycle()
    lifecycle.repository = repository
    port = ProjectRuntimeProfileTransitionPort(
        api=Api(
            (
                Lease(
                    project_id,
                    "interrupted",
                    lease_id=lease_id,
                    thread_id=thread_id,
                    sandbox_generation=interrupted.generation,
                ),
            )
        ),
        repository=repository,
        lifecycle=lifecycle,
    )

    await port.prepare("ask_user", "full_access")

    assert lifecycle.killed == []
    assert await repository.get(project_id, thread_id) == interrupted


@pytest.mark.asyncio
async def test_network_transition_kills_each_incompatible_generation_before_profile_commit() -> None:
    """Leaving an idle old-posture generation connectable would defeat revision matching."""

    repository = SandboxStoreRepository(InMemoryStore())
    first, second = uuid4(), uuid4()
    await _record(repository, project_id=first)
    await _record(repository, project_id=second)
    lifecycle = Lifecycle()
    lifecycle.repository = repository
    port = ProjectRuntimeProfileTransitionPort(
        api=Api(), repository=repository, lifecycle=lifecycle
    )

    await port.prepare("ask_user", "full_access")

    assert lifecycle.killed == [1, 1]
    assert all(
        record.state == "disposed" for record in await repository.list_records()
    )


@pytest.mark.asyncio
async def test_cleanup_failure_is_never_reclassified_as_a_safe_profile_transition() -> None:
    """Committing a new profile after an ambiguous kill would lie about the old posture."""

    repository = SandboxStoreRepository(InMemoryStore())
    await _record(repository, project_id=uuid4())
    lifecycle = Lifecycle("provider failure")
    lifecycle.repository = repository
    port = ProjectRuntimeProfileTransitionPort(
        api=Api(), repository=repository, lifecycle=lifecycle
    )

    with pytest.raises(PermissionProfileError, match="SANDBOX_CLEANUP_REQUIRED"):
        await port.prepare("full_access", "ask_user")

    assert lifecycle.killed == [1]
