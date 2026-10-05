from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from tests.support.sandbox import active_generation

from app.workspace_runtime.sandbox.lifecycle import (
    WorkspaceSandboxLifecycle,
    WorkspaceSandboxLifecycleError,
)
from app.workspace_runtime.sandbox.policy import SandboxRetentionPolicy
from app.workspace_runtime.sandbox.repository import SandboxStoreRepository
from app.workspace_runtime.sandbox.template import TemplateIdentity

_TEMPLATE = TemplateIdentity("workspace-tools-v1", "d" * 64)


class FakeSandbox:
    def __init__(self, sandbox_id: str = "private-sandbox-id") -> None:
        self.sandbox_id = sandbox_id
        self.running = True
        self.kill_calls = 0
        self.timeout: int | None = None

    async def is_running(self) -> bool:
        return self.running

    async def kill(self) -> bool:
        self.kill_calls += 1
        self.running = False
        return True

    async def set_timeout(self, timeout: int) -> None:
        self.timeout = timeout


class FailingKillSandbox(FakeSandbox):
    async def kill(self) -> bool:
        self.kill_calls += 1
        raise RuntimeError("provider failure")


def lifecycle(
    *,
    has_credential: bool = True,
    create: Callable[..., Any] | None = None,
    connect: Callable[..., Any] | None = None,
) -> tuple[WorkspaceSandboxLifecycle, SandboxStoreRepository]:
    repository = SandboxStoreRepository(InMemoryStore())
    return (
        WorkspaceSandboxLifecycle(
            repository=repository,
            has_e2b_credential=has_credential,
            create_sandbox=create,
            connect_sandbox=connect,
            template_identity=_TEMPLATE,
        ),
        repository,
    )


@pytest.mark.asyncio
async def test_create_reserves_before_offline_provider_call_without_environment_injection() -> (
    None
):
    """Moving the reservation after create would make an unknown provider result orphaned."""

    calls: list[dict[str, object]] = []
    remote = FakeSandbox()
    workspace_id = uuid4()
    thread_id = uuid4()

    async def create(**kwargs: object) -> FakeSandbox:
        calls.append(dict(kwargs))
        reserved = await repository.get(workspace_id, thread_id)
        assert reserved is not None
        assert reserved.state == "creating"
        assert reserved.sandbox_id is None
        assert reserved.network_mode == "offline"
        assert reserved.permission_profile_revision == 7
        return remote

    runtime, repository = lifecycle(create=create)
    managed = await runtime.create(
        workspace_id=workspace_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=7,
    )

    assert len(calls) == 1
    assert calls[0]["template"] == _TEMPLATE.template_id
    assert calls[0]["secure"] is True
    assert calls[0]["allow_internet_access"] is False
    assert calls[0]["timeout"] == 1800
    assert calls[0]["metadata"]["runtime-owner"] == "workspace-sandbox"
    assert (
        UUID(calls[0]["metadata"]["creation-id"])
        == managed.record.creation_correlation_id
    )
    assert "envs" not in calls[0]
    assert managed.record.sandbox_id.get_secret_value() == "private-sandbox-id"
    assert managed.sandbox is remote


@pytest.mark.asyncio
async def test_create_maps_full_access_network_posture_to_an_explicit_online_generation() -> (
    None
):
    """An online Full Access run must not inherit the offline create default."""

    calls: list[dict[str, object]] = []

    async def create(**kwargs: object) -> FakeSandbox:
        calls.append(dict(kwargs))
        return FakeSandbox()

    runtime, _repository = lifecycle(create=create)
    managed = await runtime.create(
        workspace_id=uuid4(),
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
async def test_acquire_isolates_threads_and_shares_one_same_thread_create() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    remotes: dict[str, FakeSandbox] = {}
    create_calls: list[dict[str, object]] = []
    connect_calls: list[str] = []

    async def create(**kwargs: object) -> FakeSandbox:
        create_calls.append(dict(kwargs))
        remote = FakeSandbox(f"private-{len(create_calls)}")
        remotes[remote.sandbox_id] = remote
        return remote

    async def connect(sandbox_id: str) -> FakeSandbox:
        connect_calls.append(sandbox_id)
        return remotes[sandbox_id]

    runtime = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
        connect_sandbox=connect,
        template_identity=_TEMPLATE,
    )
    workspace_id, first_thread, second_thread, lease_id = (
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
    )

    async def acquire(thread_id: UUID, run_lease: UUID):
        return await runtime.acquire(
            workspace_id=workspace_id,
            thread_id=thread_id,
            workspace_binding_version=1,
            lease_id=run_lease,
            network_mode="offline",
            permission_profile_revision=7,
        )

    same_thread = await asyncio.gather(
        acquire(first_thread, lease_id), acquire(first_thread, lease_id)
    )
    separate_thread = await acquire(second_thread, uuid4())

    assert len(create_calls) == 2
    assert same_thread[0].record.sandbox_id == same_thread[1].record.sandbox_id
    assert separate_thread.record.sandbox_id != same_thread[0].record.sandbox_id
    assert same_thread[0].record.thread_id == first_thread
    assert separate_thread.record.thread_id == second_thread
    assert connect_calls == [same_thread[0].record.sandbox_id.get_secret_value()]


@pytest.mark.asyncio
async def test_acquire_reuses_an_idle_compatible_generation_and_rebinds_lease() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    remote = FakeSandbox()
    create_calls = 0
    connect_calls = 0

    async def create(**_kwargs: object) -> FakeSandbox:
        nonlocal create_calls
        create_calls += 1
        return remote

    async def connect(_sandbox_id: str) -> FakeSandbox:
        nonlocal connect_calls
        connect_calls += 1
        return remote

    runtime = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
        connect_sandbox=connect,
        template_identity=_TEMPLATE,
    )
    workspace_id, thread_id = uuid4(), uuid4()
    initial = await runtime.acquire(
        workspace_id=workspace_id,
        thread_id=thread_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    idle = await runtime.mark_idle(initial.record)
    next_lease = uuid4()
    warm = await runtime.acquire(
        workspace_id=workspace_id,
        thread_id=thread_id,
        workspace_binding_version=1,
        lease_id=next_lease,
        network_mode="offline",
        permission_profile_revision=7,
    )

    assert create_calls == 1
    assert connect_calls == 1
    assert warm.record.generation == idle.generation
    assert warm.record.state == "active"
    assert warm.record.lease_id == next_lease
    assert warm.record.sandbox_id == initial.record.sandbox_id


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", ["binding", "profile", "network", "template"])
async def test_acquire_disposes_an_incompatible_idle_generation_before_replacement(
    changed: str,
) -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    remotes: dict[str, FakeSandbox] = {}
    create_calls: list[dict[str, object]] = []

    async def create(**kwargs: object) -> FakeSandbox:
        create_calls.append(dict(kwargs))
        remote = FakeSandbox(f"private-{len(create_calls)}")
        remotes[remote.sandbox_id] = remote
        return remote

    async def connect(sandbox_id: str) -> FakeSandbox:
        return remotes[sandbox_id]

    original = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
        connect_sandbox=connect,
        template_identity=_TEMPLATE,
    )
    workspace_id, thread_id = uuid4(), uuid4()
    first = await original.acquire(
        workspace_id=workspace_id,
        thread_id=thread_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    await original.mark_idle(first.record)

    identity = (
        TemplateIdentity("workspace-tools-v2", "9" * 64)
        if changed == "template"
        else _TEMPLATE
    )
    replacement_lifecycle = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
        connect_sandbox=connect,
        template_identity=identity,
    )
    replacement = await replacement_lifecycle.acquire(
        workspace_id=workspace_id,
        thread_id=thread_id,
        workspace_binding_version=2 if changed == "binding" else 1,
        lease_id=uuid4(),
        network_mode="online" if changed == "network" else "offline",
        permission_profile_revision=8 if changed == "profile" else 7,
    )

    assert len(create_calls) == 2
    assert remotes[first.record.sandbox_id.get_secret_value()].kill_calls == 1
    assert replacement.record.generation == first.record.generation + 1
    assert replacement.record.sandbox_id != first.record.sandbox_id
    assert replacement.record.template_id == identity.template_id
    assert replacement.record.workspace_binding_version == (
        2 if changed == "binding" else 1
    )
    assert replacement.record.network_mode == (
        "online" if changed == "network" else "offline"
    )
    assert replacement.record.permission_profile_revision == (
        8 if changed == "profile" else 7
    )


@pytest.mark.asyncio
async def test_missing_credential_fails_before_provider_creation() -> None:
    called = False

    async def create(**_kwargs: object) -> FakeSandbox:
        nonlocal called
        called = True
        return FakeSandbox()

    runtime, _repository = lifecycle(has_credential=False, create=create)
    with pytest.raises(WorkspaceSandboxLifecycleError) as error:
        await runtime.create(
            workspace_id=uuid4(),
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
        workspace_id=uuid4(),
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
    with pytest.raises(WorkspaceSandboxLifecycleError) as error:
        await runtime.connect(
            created.record.model_copy(
                update={"generation": created.record.generation + 1}
            ),
            expected_network_mode="offline",
            expected_profile_revision=7,
        )
    assert error.value.category == "SANDBOX_SESSION_LOST"
    assert (
        await repository.get(created.record.workspace_id, created.record.thread_id)
    ) == created.record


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
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    with pytest.raises(WorkspaceSandboxLifecycleError) as error:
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
    with pytest.raises(WorkspaceSandboxLifecycleError) as unavailable_error:
        await runtime.create(
            workspace_id=uuid4(),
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
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    with pytest.raises(WorkspaceSandboxLifecycleError) as kill_error:
        await runtime.kill(managed.record)

    assert kill_error.value.category == "SANDBOX_CLEANUP_REQUIRED"
    current = await repository.get(managed.record.workspace_id, managed.record.thread_id)
    assert current is not None
    assert current.generation == managed.record.generation
    assert current.state == "disposing"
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
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    killed = await runtime.kill(managed.record)

    assert killed.state == "disposed"
    assert remote.kill_calls == 1
    assert (
        await repository.get(managed.record.workspace_id, managed.record.thread_id)
        == killed
    )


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
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    runtime = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=False,
        create_sandbox=create,
        connect_sandbox=connect,
        template_identity=_TEMPLATE,
    )

    with pytest.raises(WorkspaceSandboxLifecycleError) as error:
        await runtime.kill(managed.record)

    assert error.value.category == "E2B_CREDENTIAL_MISSING"
    assert connected is False
    assert (
        await repository.get(managed.record.workspace_id, managed.record.thread_id)
    ).state == "disposing"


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
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    killed = await runtime.kill(managed.record)

    assert killed.state == "disposed"
    assert remote.kill_calls == 0
    assert (
        await repository.get(managed.record.workspace_id, managed.record.thread_id)
    ) == killed


@pytest.mark.asyncio
async def test_measured_live_cap_never_evicts_an_existing_generation() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    remote = FakeSandbox()
    policy = SandboxRetentionPolicy.model_validate_json(
        """{
          "schemaVersion":1,"idleGraceSeconds":5,"maxLiveInstances":1,
          "followUpGapSamples":20,"followUpGapP50Seconds":3,
          "followUpGapP75Seconds":5,"followUpGapP95Seconds":8,
          "simultaneousLiveSamples":20,"simultaneousLiveP50":0,
          "simultaneousLiveP95":0,"providerQuota":1,
          "estimatedMonthlyIdleCostUsd":0,"measuredAt":"2026-09-24"
        }"""
    )

    async def create(**_kwargs: object) -> FakeSandbox:
        return remote

    runtime = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
        template_identity=_TEMPLATE,
        retention_policy=policy,
    )
    first = await runtime.create(
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=1,
    )

    with pytest.raises(WorkspaceSandboxLifecycleError) as error:
        await runtime.create(
            workspace_id=uuid4(),
            workspace_binding_version=1,
            lease_id=uuid4(),
            thread_id=uuid4(),
            network_mode="offline",
            permission_profile_revision=1,
        )

    assert error.value.category == "SANDBOX_CAPACITY_EXHAUSTED"
    assert remote.kill_calls == 0
    assert (
        await repository.get(first.record.workspace_id, first.record.thread_id)
    ).state == "active"


@pytest.mark.asyncio
async def test_missing_retention_measurement_allows_nonretaining_execution(
    monkeypatch,
) -> None:
    from app.workspace_runtime.sandbox.policy import SANDBOX_RETENTION_POLICY_ENV

    monkeypatch.delenv(SANDBOX_RETENTION_POLICY_ENV, raising=False)
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        return FakeSandbox()

    runtime, _repository = lifecycle(create=create)
    managed = await runtime.create(
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=1,
    )

    assert managed.record.state == "active"
    assert calls[0]["template"] == _TEMPLATE.template_id


@pytest.mark.asyncio
async def test_missing_template_manifest_uses_sdk_default_sandbox(monkeypatch) -> None:
    monkeypatch.delenv("AGENT_SERVER_TEMPLATE_MANIFEST", raising=False)
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        return FakeSandbox()

    runtime = WorkspaceSandboxLifecycle(
        repository=SandboxStoreRepository(InMemoryStore()),
        has_e2b_credential=True,
        create_sandbox=create,
    )
    managed = await runtime.create(
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=1,
    )

    assert calls[0]["template"] is None
    assert managed.record.template_id == "e2b-default"
    assert len(managed.record.template_fingerprint) == 64


@pytest.mark.asyncio
async def test_relink_invalidates_and_kills_only_the_old_exact_generation() -> None:
    remote = FakeSandbox()

    async def create(**_kwargs: object) -> FakeSandbox:
        return remote

    async def connect(_sandbox_id: str) -> FakeSandbox:
        return remote

    runtime, repository = lifecycle(create=create, connect=connect)
    managed = await runtime.create(
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )

    invalidated = await runtime.invalidate_and_kill(
        managed.record, workspace_binding_version=2
    )

    assert invalidated.state == "disposed"
    assert remote.kill_calls == 1
    assert (
        await repository.get(managed.record.workspace_id, managed.record.thread_id)
        == invalidated
    )


@pytest.mark.asyncio
async def test_stale_cleanup_cannot_clear_a_newer_generation_mapping() -> None:
    first_remote = FakeSandbox("first-private-id")

    async def create(**_kwargs: object) -> FakeSandbox:
        return first_remote

    runtime, repository = lifecycle(create=create)
    first = await runtime.create(
        workspace_id=uuid4(),
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=7,
    )
    disposing = await repository.mark_cleanup_required(first.record)
    killed = await repository.mark_killed(disposing)
    newer = await active_generation(
        repository,
        workspace_id=first.record.workspace_id,
        workspace_binding_version=2,
        sandbox_id="second-private-id",
        lease_id=uuid4(),
        thread_id=first.record.thread_id,
        expected=killed,
        template_id=_TEMPLATE.template_id,
        template_fingerprint=_TEMPLATE.fingerprint,
    )

    with pytest.raises(WorkspaceSandboxLifecycleError) as error:
        await runtime.kill(first.record)

    assert error.value.category == "SANDBOX_SESSION_LOST"
    assert (
        await repository.get(first.record.workspace_id, first.record.thread_id) == newer
    )
