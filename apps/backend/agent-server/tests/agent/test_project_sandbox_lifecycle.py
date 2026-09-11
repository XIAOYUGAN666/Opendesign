from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.project_runtime.sandbox.lifecycle import (
    ProjectSandboxLifecycle,
    ProjectSandboxLifecycleError,
)
from app.project_runtime.sandbox.repository import SandboxStoreRepository


class FakeSandbox:
    def __init__(self, sandbox_id: str = "private-sandbox-id") -> None:
        self.sandbox_id = sandbox_id
        self.running = True
        self.kill_calls = 0

    async def is_running(self) -> bool:
        return self.running

    async def kill(self) -> bool:
        self.kill_calls += 1
        self.running = False
        return True


class FailingKillSandbox(FakeSandbox):
    async def kill(self) -> bool:
        self.kill_calls += 1
        raise RuntimeError("provider failure")


def lifecycle(
    *,
    has_credential: bool = True,
    create: Callable[..., Any] | None = None,
    connect: Callable[..., Any] | None = None,
) -> tuple[ProjectSandboxLifecycle, SandboxStoreRepository]:
    repository = SandboxStoreRepository(InMemoryStore())
    return (
        ProjectSandboxLifecycle(
            repository=repository,
            has_e2b_credential=has_credential,
            create_sandbox=create,
            connect_sandbox=connect,
        ),
        repository,
    )


@pytest.mark.asyncio
async def test_create_reserves_before_offline_provider_call_without_environment_injection() -> None:
    """Moving the reservation after create would make an unknown provider result orphaned."""

    calls: list[dict[str, object]] = []
    remote = FakeSandbox()
    project_id = uuid4()

    async def create(**kwargs: object) -> FakeSandbox:
        calls.append(dict(kwargs))
        reserved = await repository.get(project_id)
        assert reserved is not None
        assert reserved.state == "creating"
        assert reserved.sandbox_id is None
        assert reserved.network_mode == "offline"
        assert reserved.permission_profile_revision == 7
        return remote

    runtime, repository = lifecycle(create=create)
    managed = await runtime.create(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    assert len(calls) == 1
    assert calls[0]["secure"] is True
    assert calls[0]["allow_internet_access"] is False
    assert calls[0]["timeout"] == 1800
    assert calls[0]["metadata"]["runtime-owner"] == "project-sandbox"
    assert UUID(calls[0]["metadata"]["creation-id"]) == managed.record.creation_correlation_id
    assert "envs" not in calls[0]
    assert managed.record.sandbox_id.get_secret_value() == "private-sandbox-id"
    assert managed.sandbox is remote


@pytest.mark.asyncio
async def test_create_maps_full_access_network_posture_to_an_explicit_online_generation() -> None:
    """An online Full Access run must not inherit the offline create default."""

    calls: list[dict[str, object]] = []

    async def create(**kwargs: object) -> FakeSandbox:
        calls.append(dict(kwargs))
        return FakeSandbox()

    runtime, _repository = lifecycle(create=create)
    managed = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="online",
        permission_profile_revision=8,
    )

    assert calls[0]["allow_internet_access"] is True
    assert managed.record.network_mode == "online"
    assert managed.record.permission_profile_revision == 8


@pytest.mark.asyncio
async def test_missing_credential_fails_before_provider_creation() -> None:
    called = False

    async def create(**_kwargs: object) -> FakeSandbox:
        nonlocal called
        called = True
        return FakeSandbox()

    runtime, _repository = lifecycle(has_credential=False, create=create)
    with pytest.raises(ProjectSandboxLifecycleError) as error:
        await runtime.create(
            project_id=uuid4(),
            workspace_binding_version=1,
            lease_id=uuid4(),
            thread_id=uuid4(),
            network_mode="offline",
            permission_profile_revision=7,
        )

    assert error.value.category == "E2B_CREDENTIAL_MISSING"
    assert called is False


@pytest.mark.asyncio
async def test_connect_reuses_only_the_exact_current_generation() -> None:
    remote = FakeSandbox()
    connects: list[str] = []

    async def create(**_kwargs: object) -> FakeSandbox:
        return remote

    async def connect(sandbox_id: str) -> FakeSandbox:
        connects.append(sandbox_id)
        return remote

    runtime, repository = lifecycle(create=create, connect=connect)
    created = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    reconnected = await runtime.connect(
        created.record,
        expected_network_mode="offline",
        expected_profile_revision=7,
    )

    assert reconnected.record == created.record
    assert connects == ["private-sandbox-id"]
    with pytest.raises(ProjectSandboxLifecycleError) as error:
        await runtime.connect(
            created.record.model_copy(update={"generation": created.record.generation + 1}),
            expected_network_mode="offline",
            expected_profile_revision=7,
        )
    assert error.value.category == "SANDBOX_SESSION_LOST"
    assert (await repository.get(created.record.project_id)) == created.record


@pytest.mark.asyncio
async def test_connect_reports_a_lost_generation_without_exposing_its_vendor_id() -> (
    None
):
    remote = FakeSandbox("private-lost-id")
    remote.running = False

    async def create(**_kwargs: object) -> FakeSandbox:
        return FakeSandbox()

    async def connect(_sandbox_id: str) -> FakeSandbox:
        return remote

    runtime, _repository = lifecycle(create=create, connect=connect)
    created = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    with pytest.raises(ProjectSandboxLifecycleError) as error:
        await runtime.connect(
            created.record,
            expected_network_mode="offline",
            expected_profile_revision=7,
        )

    assert error.value.category == "SANDBOX_SESSION_LOST"
    assert "private-lost-id" not in str(error.value)


@pytest.mark.asyncio
async def test_provider_failures_are_safe_and_failed_kill_keeps_only_current_generation_blocked() -> (
    None
):
    async def unavailable(**_kwargs: object) -> FakeSandbox:
        raise RuntimeError("provider mentions private secret")

    runtime, _repository = lifecycle(create=unavailable)
    with pytest.raises(ProjectSandboxLifecycleError) as unavailable_error:
        await runtime.create(
            project_id=uuid4(),
            workspace_binding_version=1,
            lease_id=uuid4(),
            thread_id=uuid4(),
            network_mode="offline",
            permission_profile_revision=7,
        )
    assert unavailable_error.value.category == "E2B_UNAVAILABLE"
    assert "private secret" not in str(unavailable_error.value)

    remote = FailingKillSandbox()

    async def create(**_kwargs: object) -> FailingKillSandbox:
        return remote

    async def connect(_sandbox_id: str) -> FailingKillSandbox:
        return remote

    runtime, repository = lifecycle(create=create, connect=connect)
    managed = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    with pytest.raises(ProjectSandboxLifecycleError) as kill_error:
        await runtime.kill(managed.record)

    assert kill_error.value.category == "SANDBOX_CLEANUP_REQUIRED"
    current = await repository.get(managed.record.project_id)
    assert current is not None
    assert current.generation == managed.record.generation
    assert current.state == "cleanup_required"
    assert remote.kill_calls == 1


@pytest.mark.asyncio
async def test_terminal_kill_marks_the_exact_generation_killed() -> None:
    remote = FakeSandbox()

    async def create(**_kwargs: object) -> FakeSandbox:
        return remote

    async def connect(_sandbox_id: str) -> FakeSandbox:
        return remote

    runtime, repository = lifecycle(create=create, connect=connect)
    managed = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    killed = await runtime.kill(managed.record)

    assert killed.state == "killed"
    assert remote.kill_calls == 1
    assert await repository.get(managed.record.project_id) == killed


@pytest.mark.asyncio
async def test_cleanup_requires_a_credential_before_connecting_to_the_provider() -> (
    None
):
    connected = False

    async def create(**_kwargs: object) -> FakeSandbox:
        return FakeSandbox()

    async def connect(_sandbox_id: str) -> FakeSandbox:
        nonlocal connected
        connected = True
        return FakeSandbox()

    # Seed through a credentialed lifecycle, then exercise credential-less cleanup.
    seeded, repository = lifecycle(create=create, connect=connect)
    managed = await seeded.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    runtime = ProjectSandboxLifecycle(
        repository=repository,
        has_e2b_credential=False,
        create_sandbox=create,
        connect_sandbox=connect,
    )

    with pytest.raises(ProjectSandboxLifecycleError) as error:
        await runtime.kill(managed.record)

    assert error.value.category == "E2B_CREDENTIAL_MISSING"
    assert connected is False
    assert (await repository.get(managed.record.project_id)).state == "cleanup_required"


@pytest.mark.asyncio
async def test_cleanup_treats_an_already_stopped_exact_generation_as_killed() -> None:
    remote = FakeSandbox()

    async def create(**_kwargs: object) -> FakeSandbox:
        return remote

    async def connect(_sandbox_id: str) -> FakeSandbox:
        remote.running = False
        return remote

    runtime, repository = lifecycle(create=create, connect=connect)
    managed = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    killed = await runtime.kill(managed.record)

    assert killed.state == "killed"
    assert remote.kill_calls == 0
    assert (await repository.get(managed.record.project_id)) == killed


@pytest.mark.asyncio
async def test_relink_invalidates_and_kills_only_the_old_exact_generation() -> None:
    remote = FakeSandbox()

    async def create(**_kwargs: object) -> FakeSandbox:
        return remote

    async def connect(_sandbox_id: str) -> FakeSandbox:
        return remote

    runtime, repository = lifecycle(create=create, connect=connect)
    managed = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    invalidated = await runtime.invalidate_and_kill(
        managed.record, workspace_binding_version=2
    )

    assert invalidated.state == "killed"
    assert remote.kill_calls == 1
    assert await repository.get(managed.record.project_id) == invalidated


@pytest.mark.asyncio
async def test_stale_cleanup_cannot_clear_a_newer_generation_mapping() -> None:
    first_remote = FakeSandbox("first-private-id")

    async def create(**_kwargs: object) -> FakeSandbox:
        return first_remote

    runtime, repository = lifecycle(create=create)
    first = await runtime.create(
        project_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    killed = await repository.transition(first.record, state="killed")
    newer = await repository.create_generation(
        project_id=first.record.project_id,
        workspace_binding_version=2,
        sandbox_id="second-private-id",
        lease_id=uuid4(),
        thread_id=uuid4(),
        expected=killed,
    )

    with pytest.raises(ProjectSandboxLifecycleError) as error:
        await runtime.kill(first.record)

    assert error.value.category == "SANDBOX_SESSION_LOST"
    assert await repository.get(first.record.project_id) == newer
