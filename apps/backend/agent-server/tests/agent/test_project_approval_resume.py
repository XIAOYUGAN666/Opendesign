from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

import app.agent.agent as agent_module
from app.agent.approval_state import PendingApprovalSnapshot
from app.agent.run_context import EffectiveRunContext
from app.permission_profile.composition import (
    create_application_permission_profile_composition,
)
from app.permission_profile.types import ApplicationPermissionProfile
from app.project_runtime.api_server_client import UnresolvedWorkspaceLease
from app.project_runtime.approval_resume import (
    ApprovalResumeError,
    ApprovalResumeResolution,
    ApprovalResumeResolver,
)
from app.project_runtime.sandbox.repository import SandboxStoreRepository
from app.project_runtime.workspace_draft import DraftReference


def _profile(profile: str, revision: int) -> ApplicationPermissionProfile:
    return ApplicationPermissionProfile.model_validate(
        {
            "profile": profile,
            "revision": revision,
            "schemaVersion": 1,
            "updatedAt": "2026-09-12T00:00:00Z",
        }
    )


def _context() -> EffectiveRunContext:
    return EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        project_id=uuid4(),
        workspace_binding_version=3,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=7,
        reviewer_route="human",
    )


def _lease(context: EffectiveRunContext, **update: object) -> UnresolvedWorkspaceLease:
    value: dict[str, object] = {
        "schemaVersion": 1,
        "leaseId": str(context.workspace_run_lease_id),
        "projectId": str(context.project_id),
        "threadId": str(context.thread_id),
        "workspaceBindingVersion": context.workspace_binding_version,
        "state": "interrupted",
        "heartbeatDeadline": None,
        "snapshotId": str(context.workspace_snapshot_id),
        "sandboxGeneration": context.sandbox_generation,
        "changeSetId": None,
        "changeSetState": None,
    }
    value.update(update)
    return UnresolvedWorkspaceLease.model_validate(value)


class Api:
    def __init__(self, leases: tuple[UnresolvedWorkspaceLease, ...]) -> None:
        self.leases = leases
        self.calls: list[UUID] = []
        self.draft_calls: list[DraftReference] = []

    async def list_unresolved_workspace_run_leases(self, *, thread_id: UUID):
        self.calls.append(thread_id)
        return self.leases

    async def get_workspace_task_draft(self, reference: DraftReference) -> None:
        self.draft_calls.append(reference)


class CurrentBinding:
    def __init__(
        self, context: EffectiveRunContext, *, project_id: UUID | None = None
    ) -> None:
        self._context = context
        self._project_id = project_id or context.project_id
        self.calls: list[UUID] = []

    async def resolve(self, thread_id: UUID):
        self.calls.append(thread_id)
        return SimpleNamespace(
            binding=SimpleNamespace(
                project_id=self._project_id,
                workspace_binding_version=self._context.workspace_binding_version,
            )
        )


async def _interrupted_record(
    repository: SandboxStoreRepository, context: EffectiveRunContext
):
    running = await repository.create_generation(
        project_id=context.project_id,
        workspace_binding_version=context.workspace_binding_version,
        sandbox_id="test-only-private-id",
        lease_id=context.workspace_run_lease_id,
        thread_id=context.thread_id,
        permission_profile_revision=context.permission_profile_revision,
        template_id="workspace-tools-v1",
        template_fingerprint="2" * 64,
        expected=None,
    )
    return await repository.transition(running, state="interrupted")


@pytest.mark.asyncio
async def test_resume_resolution_preserves_frozen_ask_context_after_auto_revision() -> (
    None
):
    context = _context()
    repository = SandboxStoreRepository(InMemoryStore())
    record = await _interrupted_record(repository, context)
    binding = CurrentBinding(context)
    api = Api((_lease(context),))
    resolver = ApprovalResumeResolver(
        api=api,
        project_resolver=binding,
        repository=repository,
    )

    resolution = await resolver.resolve(
        thread_id=context.thread_id,
        pending=PendingApprovalSnapshot(context.thread_id, context, ()),
        current_profile=_profile("auto_review", 8),
    )

    assert resolution.effective_run_context == context
    assert resolution.lease.lease_id == context.workspace_run_lease_id
    assert resolution.snapshot.snapshot_id == context.workspace_snapshot_id
    assert resolution.record == record
    assert binding.calls == [context.thread_id]
    assert api.calls == [context.thread_id]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("lease_update", "record", "expected"),
    [
        ({"state": "active"}, True, "SANDBOX_SESSION_LOST"),
        (
            {"changeSetId": str(uuid4()), "changeSetState": "ready"},
            True,
            "SANDBOX_SESSION_LOST",
        ),
        ({"sandboxGeneration": 2}, True, "SANDBOX_SESSION_LOST"),
        ({"projectId": str(uuid4())}, True, "SANDBOX_SESSION_LOST"),
        ({"threadId": str(uuid4())}, True, "SANDBOX_SESSION_LOST"),
        ({"leaseId": str(uuid4())}, True, "SANDBOX_SESSION_LOST"),
        ({"snapshotId": str(uuid4())}, True, "SANDBOX_SESSION_LOST"),
        ({"workspaceBindingVersion": 4}, True, "SANDBOX_SESSION_LOST"),
        ({}, False, "SANDBOX_SESSION_LOST"),
    ],
)
async def test_rejects_non_exact_retained_state_without_resource_creation(
    lease_update: dict[str, object], record: bool, expected: str
) -> None:
    context = _context()
    repository = SandboxStoreRepository(InMemoryStore())
    if record:
        await _interrupted_record(repository, context)
    binding = CurrentBinding(context)
    api = Api((_lease(context, **lease_update),))
    resolver = ApprovalResumeResolver(
        api=api,
        project_resolver=binding,
        repository=repository,
    )

    with pytest.raises(ApprovalResumeError) as error:
        await resolver.resolve(
            thread_id=context.thread_id,
            pending=PendingApprovalSnapshot(context.thread_id, context, ()),
            current_profile=_profile("ask_user", 7),
        )

    assert error.value.category == expected
    assert binding.calls == [context.thread_id]
    assert api.calls == [context.thread_id]


@pytest.mark.asyncio
async def test_rejects_binding_change_or_online_posture_before_connect() -> None:
    context = _context()
    repository = SandboxStoreRepository(InMemoryStore())
    await _interrupted_record(repository, context)
    api = Api((_lease(context),))
    changed_binding = CurrentBinding(context, project_id=uuid4())
    resolver = ApprovalResumeResolver(
        api=api,
        project_resolver=changed_binding,
        repository=repository,
    )

    with pytest.raises(ApprovalResumeError, match="WORKSPACE_BINDING_CHANGED"):
        await resolver.resolve(
            thread_id=context.thread_id,
            pending=PendingApprovalSnapshot(context.thread_id, context, ()),
            current_profile=_profile("ask_user", 7),
        )
    assert api.calls == []

    offline_binding = CurrentBinding(context)
    offline_resolver = ApprovalResumeResolver(
        api=api,
        project_resolver=offline_binding,
        repository=repository,
    )
    with pytest.raises(ApprovalResumeError, match="PERMISSION_PROFILE_UNAVAILABLE"):
        await offline_resolver.resolve(
            thread_id=context.thread_id,
            pending=PendingApprovalSnapshot(context.thread_id, context, ()),
            current_profile=_profile("full_access", 9),
        )
    assert offline_binding.calls == []
    assert api.calls == []


@pytest.mark.asyncio
async def test_v2_resume_verifies_exact_task_draft_without_requiring_old_sandbox() -> None:
    base = _context()
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=base.logical_run_id,
        overlay_version=5,
        interrupt_id="sealed-stage-1",
    )
    effective = base.model_copy(
        update={
            "workspace_task_id": reference.task_id,
            "workspace_overlay_version": 4,
            "workspace_snapshot_id": None,
            "workspace_run_lease_id": None,
            "sandbox_generation": None,
        }
    )
    repository = SandboxStoreRepository(InMemoryStore())
    binding = CurrentBinding(effective)
    api = Api(())
    resolver = ApprovalResumeResolver(
        api=api, project_resolver=binding, repository=repository
    )

    resolution = await resolver.resolve(
        thread_id=effective.thread_id,
        pending=PendingApprovalSnapshot(
            effective.thread_id, effective, (), reference
        ),
        current_profile=_profile("ask_user", 7),
    )

    assert resolution.draft_reference == reference
    assert resolution.lease is None
    assert resolution.snapshot is None
    assert resolution.record is None
    assert api.draft_calls == [reference]
    assert api.calls == []


@pytest.mark.asyncio
async def test_v2_resume_rejects_missing_draft_for_task_context() -> None:
    effective = _context().model_copy(
        update={
            "workspace_task_id": uuid4(),
            "workspace_overlay_version": 2,
            "workspace_snapshot_id": None,
            "workspace_run_lease_id": None,
            "sandbox_generation": None,
        }
    )
    resolver = ApprovalResumeResolver(
        api=Api(()),
        project_resolver=CurrentBinding(effective),
        repository=SandboxStoreRepository(InMemoryStore()),
    )

    with pytest.raises(
        ApprovalResumeError, match="WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND"
    ):
        await resolver.resolve(
            thread_id=effective.thread_id,
            pending=PendingApprovalSnapshot(effective.thread_id, effective, ()),
            current_profile=_profile("ask_user", 7),
        )

@pytest.mark.asyncio
async def test_graph_factory_reconnects_frozen_context_without_opening_a_replacement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = _context()
    composition = create_application_permission_profile_composition()
    runtime = SimpleNamespace(store=InMemoryStore())
    await runtime.store.aput(
        ("application", "permission-profile"),
        "current",
        _profile("auto_review", 8).storage_value(),
    )
    lease = SimpleNamespace(
        lease_id=context.workspace_run_lease_id,
        project_id=context.project_id,
        thread_id=context.thread_id,
        workspace_binding_version=context.workspace_binding_version,
        state="interrupted",
    )
    snapshot = SimpleNamespace(snapshot_id=context.workspace_snapshot_id)
    record = SimpleNamespace(
        generation=context.sandbox_generation,
        network_mode="offline",
        permission_profile_revision=context.permission_profile_revision,
    )
    reconnect_calls: list[dict[str, object]] = []
    admitted: list[UUID] = []

    class StateClient:
        def __init__(self, _environment: object) -> None:
            pass

        async def read_pending(self, thread_id: UUID):
            assert thread_id == context.thread_id
            return PendingApprovalSnapshot(thread_id, context, ())

    class ResumeResolver:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def resolve(self, **kwargs: object) -> ApprovalResumeResolution:
            assert kwargs["thread_id"] == context.thread_id
            assert kwargs["current_profile"] == _profile("auto_review", 8)
            return ApprovalResumeResolution(
                effective_run_context=context,
                lease=lease,
                snapshot=snapshot,
                record=record,
            )

    class Session:
        managed = SimpleNamespace(record=record, sandbox=object())

        @classmethod
        async def open(cls, **_kwargs: object):
            raise AssertionError("approval resume must not open a replacement session")

        @classmethod
        async def reconnect(cls, **kwargs: object):
            reconnect_calls.append(kwargs)
            return cls()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: object) -> bool:
            return False

    original_admit = composition.coordinator.admit

    async def admit(logical_run_id: UUID, profile: ApplicationPermissionProfile):
        admitted.append(logical_run_id)
        return await original_admit(logical_run_id, profile)

    monkeypatch.setattr(
        agent_module,
        "get_application_permission_profile_composition",
        lambda: composition,
    )
    monkeypatch.setattr(agent_module, "load_api_server_environment", lambda _env: object())
    monkeypatch.setattr(agent_module, "load_project_control_environment", lambda _env: object())
    monkeypatch.setattr(agent_module, "load_permission_profile_control_environment", lambda _env: object())
    monkeypatch.setattr(agent_module, "ApprovalStateClient", StateClient)
    monkeypatch.setattr(
        agent_module, "ApiServerProjectClient", lambda _environment: object()
    )
    monkeypatch.setattr(
        agent_module, "AgentRuntimeThreadClient", lambda _environment: object()
    )
    monkeypatch.setattr(agent_module, "ProjectRuntimeResolver", lambda *_args: object())
    monkeypatch.setattr(agent_module, "ApprovalResumeResolver", ResumeResolver)
    monkeypatch.setattr(
        agent_module, "ProjectSandboxLifecycle", lambda **_kwargs: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceSynchronizer", lambda _api: object())
    monkeypatch.setattr(agent_module, "ProjectExecutionSession", Session)
    monkeypatch.setattr(composition.coordinator, "admit", admit)

    async with agent_module.open_project_execution(
        config={
            "configurable": {
                "thread_id": str(context.thread_id),
                "run_id": str(uuid4()),
            }
        },
        runtime=runtime,
    ) as execution:
        assert execution.effective_run_context == context
        assert execution.session.managed.record is record

    assert admitted == [context.logical_run_id]
    assert reconnect_calls == [
        {
            "api": reconnect_calls[0]["api"],
            "lifecycle": reconnect_calls[0]["lifecycle"],
            "synchronizer": reconnect_calls[0]["synchronizer"],
            "lease": lease,
            "snapshot": snapshot,
            "record": record,
            "workspace_binding_version": context.workspace_binding_version,
            "expected_network_mode": "offline",
            "expected_profile_revision": context.permission_profile_revision,
        }
    ]
