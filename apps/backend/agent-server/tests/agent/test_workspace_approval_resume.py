from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from tests.support.sandbox import active_generation
from pydantic import ValidationError

import app.agent.agent as agent_module
from app.agent.approval_state import PendingApprovalInterrupt, PendingApprovalSnapshot
from app.agent.params.middleware.approval.interrupts import ApprovalInterruptPayload
from app.agent.params.middleware.approval.types import NormalizedAction, ToolIdentity
from app.agent.run_context import EffectiveRunContext, reviewer_route_for_profile
from app.permission_profile.composition import (
    create_application_permission_profile_composition,
)
from app.permission_profile.types import ApplicationPermissionProfile
from app.workspace_runtime.api_server_client import UnresolvedWorkspaceLease
from app.workspace_runtime.approval_resume import (
    ApprovalResumeError,
    ApprovalResumeResolution,
    ApprovalResumeResolver,
)
from app.workspace_runtime.sandbox.repository import SandboxStoreRepository
from app.workspace_runtime.workspace_draft import DraftReference


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_second_interrupt_checkpoints_the_opened_workspace_authority(decision):
    from langchain.agents import create_agent
    from langchain_core.messages import AIMessage, ToolMessage
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command

    from app.agent.approval_state import ApprovalStateClient
    from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
    from app.agent.params.middleware.approval.interrupts import (
        ApprovalInterruptResponse,
    )
    from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
    from app.agent.params.middleware.workspace_session.middleware import (
        WorkspaceSessionMiddleware,
    )
    from app.security.approval_resume import ApprovalResumeCoordinator
    from app.security.approval_resume import ApprovalResumeError as BoundaryError
    from tests.agent.test_approval_hitl import Model

    context = _context().model_copy(
        update={
            "workspace_snapshot_id": None,
            "workspace_run_lease_id": None,
            "sandbox_generation": None,
        }
    )
    task_id, snapshot_id, lease_id = uuid4(), uuid4(), uuid4()
    writes = []
    seals = []

    class Session:
        task = SimpleNamespace(
            task_id=task_id, overlay_version=0, base_snapshot_id=snapshot_id
        )
        lease = SimpleNamespace(lease_id=lease_id)
        managed = SimpleNamespace(record=SimpleNamespace(generation=3))

        async def __aenter__(self):
            return self

        async def finish(self, **_kwargs):
            pass

        async def seal_pending_draft(self, interrupt_id):
            reference = DraftReference(
                task_id=task_id,
                overlay_version=1,
                logical_run_id=context.logical_run_id,
                interrupt_id=interrupt_id,
            )
            seals.append(reference)
            return reference

    async def open_session():
        return Session()

    scope = WorkspaceRunScope(open_session)
    scope.effective_run_context = context

    @tool
    async def execute(command: str) -> str:
        """Write a deterministic in-memory workspace marker."""
        writes.append(command)
        return "8 bytes written"

    graph = create_agent(
        Model(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {"id": call_id, "name": "execute", "args": {"command": call_id}}
                    ],
                )
                for call_id in ("first-write", "second-write")
            ]
            + [AIMessage(content="finished")]
        ),
        tools=[execute],
        middleware=[
            ApprovalPolicyMiddleware(workspace_scope=scope),
            WorkspaceSessionMiddleware(scope, context),
        ],
        checkpointer=InMemorySaver(),
        store=InMemoryStore(),
    )
    config = {
        "configurable": {"thread_id": str(context.thread_id), "run_id": str(uuid4())}
    }
    assert UUID(config["configurable"]["run_id"]) != context.logical_run_id

    class CheckpointReader(ApprovalStateClient):
        async def _get_state(self, thread_id):
            assert thread_id == context.thread_id
            snapshot = await graph.aget_state(config)
            return {
                "values": snapshot.values,
                "checkpoint": {
                    "checkpoint_id": snapshot.config["configurable"]["checkpoint_id"]
                },
                "tasks": [
                    {
                        "name": task.name,
                        "interrupts": [
                            {"id": item.id, "value": item.value}
                            for item in task.interrupts
                        ],
                    }
                    for task in snapshot.tasks
                ],
            }

    reader = CheckpointReader(None)
    coordinator = ApprovalResumeCoordinator(reader)
    await graph.ainvoke(
        {"messages": [{"role": "user", "content": "write twice"}]}, config
    )
    first = await reader.read_pending(context.thread_id)
    assert first.workspace_draft is None
    assert first.effective_run_context == context
    assert not scope.started
    first_id = first.interrupts[0].interrupt_id
    claim = await coordinator.validate_and_claim(
        context.thread_id,
        {first_id: ApprovalInterruptResponse(decisions=[{"type": "approve"}])},
    )
    config["configurable"]["run_id"] = str(uuid4())
    await graph.ainvoke(
        Command(resume={first_id: claim.responses[first_id].official_response()}),
        config,
    )
    assert writes == ["first-write"]
    assert len(seals) == 1

    # Read the real compiled graph's public checkpoint through the production
    # strict reader, rather than constructing a matching context/draft by hand.
    pending = await reader.read_pending(context.thread_id)
    assert pending.workspace_draft == seals[0]
    assert pending.effective_run_context == scope.effective_run_context
    effective = pending.effective_run_context
    assert effective.workspace_task_id == task_id
    assert effective.workspace_overlay_version == 0
    assert effective.workspace_snapshot_id == snapshot_id
    assert effective.workspace_run_lease_id == lease_id
    assert effective.sandbox_generation == 3
    assert effective.logical_run_id == context.logical_run_id
    second_id = pending.interrupts[0].interrupt_id
    responses = {second_id: ApprovalInterruptResponse(decisions=[{"type": decision}])}
    claim = await coordinator.validate_and_claim(context.thread_id, responses)
    with pytest.raises(BoundaryError, match="APPROVAL_RESPONSE_CONFLICT"):
        await coordinator.validate_and_claim(context.thread_id, responses)
    config["configurable"]["run_id"] = str(uuid4())
    final = await graph.ainvoke(
        Command(resume={second_id: claim.responses[second_id].official_response()}),
        config,
    )
    assert writes == (
        ["first-write", "second-write"] if decision == "approve" else ["first-write"]
    )
    receipts = [item for item in final["messages"] if isinstance(item, ToolMessage)]
    assert len(receipts) == 2
    assert receipts[0].content == "8 bytes written"
    assert receipts[1].status == ("success" if decision == "approve" else "error")
    assert await reader.read_pending(context.thread_id) is None
    with pytest.raises(BoundaryError, match="APPROVAL_INTERRUPT_STALE"):
        await coordinator.validate_and_claim(context.thread_id, responses)
    assert final["workspace_draft"] is None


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
        web_access_enabled=False,
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=3,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=7,
        reviewer_route="human",
        plugin_scope_ref="ps_" + "a" * 32,
    )


def _lease(context: EffectiveRunContext, **update: object) -> UnresolvedWorkspaceLease:
    value: dict[str, object] = {
        "schemaVersion": 1,
        "leaseId": str(context.workspace_run_lease_id),
        "workspaceId": str(context.workspace_id),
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
        self, context: EffectiveRunContext, *, workspace_id: UUID | None = None
    ) -> None:
        self._context = context
        self._workspace_id = workspace_id or context.workspace_id
        self.calls: list[UUID] = []

    async def resolve(self, thread_id: UUID):
        self.calls.append(thread_id)
        return SimpleNamespace(
            binding=SimpleNamespace(
                workspace_id=self._workspace_id,
                workspace_binding_version=self._context.workspace_binding_version,
            )
        )


async def _interrupted_record(
    repository: SandboxStoreRepository, context: EffectiveRunContext
):
    running = await active_generation(
        repository,
        workspace_id=context.workspace_id,
        workspace_binding_version=context.workspace_binding_version,
        sandbox_id="test-only-private-id",
        lease_id=context.workspace_run_lease_id,
        thread_id=context.thread_id,
        permission_profile_revision=context.permission_profile_revision,
        template_id="workspace-tools-v1",
        template_fingerprint="2" * 64,
        expected=None,
    )
    return await repository.mark_idle(running, keep_lease=True)


def test_retired_run_context_schema_is_rejected() -> None:
    with pytest.raises(ValidationError):
        EffectiveRunContext.model_validate(
            {**_context().storage_value(), "schemaVersion": 1}
        )


@pytest.mark.asyncio
async def test_retired_retained_generation_resume_is_rejected() -> None:
    context = _context()
    repository = SandboxStoreRepository(InMemoryStore())
    await _interrupted_record(repository, context)
    resolver = ApprovalResumeResolver(
        api=Api((_lease(context),)),
        workspace_resolver=CurrentBinding(context),
    )
    with pytest.raises(ApprovalResumeError, match="SANDBOX_SESSION_LOST"):
        await resolver.resolve(
            thread_id=context.thread_id,
            pending=PendingApprovalSnapshot(context.thread_id, context, ()),
        )


@pytest.mark.asyncio
async def test_resume_resolution_preserves_frozen_ask_context_after_auto_revision() -> (
    None
):
    context = _context().model_copy(
        update={
            "workspace_snapshot_id": None,
            "workspace_run_lease_id": None,
            "sandbox_generation": None,
        }
    )
    binding = CurrentBinding(context)
    api = Api(())
    resolver = ApprovalResumeResolver(
        api=api,
        workspace_resolver=binding,
    )

    resolution = await resolver.resolve(
        thread_id=context.thread_id,
        pending=PendingApprovalSnapshot(context.thread_id, context, ()),
    )

    assert resolution.effective_run_context == context
    assert resolution.draft_reference is None
    assert binding.calls == [context.thread_id]
    assert api.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("profile", "preference", "allowed"),
    [
        ("full_access", "prompt", True),
        ("auto_review", "prompt", True),
        ("full_access", "auto", False),
        ("auto_review", "writes", False),
    ],
)
async def test_resume_explicit_mcp_approval_under_other_workspace_profiles(
    profile, preference, allowed
):
    context = _context().model_copy(
        update={
            "workspace_snapshot_id": None,
            "workspace_run_lease_id": None,
            "sandbox_generation": None,
            "permission_profile": profile,
            "reviewer_route": reviewer_route_for_profile(profile),
            "sandbox_network_mode": "online" if profile == "full_access" else "offline",
        }
    )
    action = NormalizedAction(
        kind="mcp",
        tool_name="inspect",
        normalized_payload={"toolApprovalPreference": preference},
        normalized_action_hash="a" * 64,
        risk="read_only",
        tool_identity=ToolIdentity("server", "inspect"),
    )
    payload = ApprovalInterruptPayload.model_validate(
        {
            "action_requests": [
                {
                    "name": "inspect",
                    "args": {
                        "tool_call_id": "call",
                        "action_hash": action.normalized_action_hash,
                        "display": {"title": "Inspect", "summary": "Inspect"},
                        "reason": "Approval required",
                        "allowed_options": ["deny", "once"],
                    },
                }
            ],
            "review_configs": [
                {"action_name": "inspect", "allowed_decisions": ["approve", "reject"]}
            ],
        }
    )
    resolver = ApprovalResumeResolver(
        api=Api(()), workspace_resolver=CurrentBinding(context)
    )
    snapshot = PendingApprovalSnapshot(
        context.thread_id,
        context,
        (PendingApprovalInterrupt("interrupt", payload),),
        pending_actions=(
            {"toolCallId": "call", "route": "human", "action": action.storage_value()},
        ),
    )
    if allowed:
        result = await resolver.resolve(thread_id=context.thread_id, pending=snapshot)
        assert result.effective_run_context == context
    else:
        with pytest.raises(ApprovalResumeError, match="PERMISSION_PROFILE_UNAVAILABLE"):
            await resolver.resolve(thread_id=context.thread_id, pending=snapshot)


@pytest.mark.asyncio
async def test_rejects_binding_change_or_online_posture_before_connect() -> None:
    context = _context()
    repository = SandboxStoreRepository(InMemoryStore())
    await _interrupted_record(repository, context)
    api = Api((_lease(context),))
    changed_binding = CurrentBinding(context, workspace_id=uuid4())
    resolver = ApprovalResumeResolver(
        api=api,
        workspace_resolver=changed_binding,
    )

    with pytest.raises(ApprovalResumeError, match="WORKSPACE_BINDING_CHANGED"):
        await resolver.resolve(
            thread_id=context.thread_id,
            pending=PendingApprovalSnapshot(context.thread_id, context, ()),
        )
    assert api.calls == []


@pytest.mark.asyncio
async def test_task_resume_verifies_exact_task_draft_without_requiring_old_sandbox() -> (
    None
):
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
    resolver = ApprovalResumeResolver(api=api, workspace_resolver=binding)

    resolution = await resolver.resolve(
        thread_id=effective.thread_id,
        pending=PendingApprovalSnapshot(effective.thread_id, effective, (), reference),
    )

    assert resolution.draft_reference == reference
    assert api.draft_calls == [reference]
    assert api.calls == []


@pytest.mark.asyncio
async def test_task_resume_rejects_missing_draft_for_task_context() -> None:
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
        workspace_resolver=CurrentBinding(effective),
    )

    with pytest.raises(
        ApprovalResumeError, match="WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND"
    ):
        await resolver.resolve(
            thread_id=effective.thread_id,
            pending=PendingApprovalSnapshot(effective.thread_id, effective, ()),
        )


@pytest.mark.asyncio
async def test_graph_factory_restores_frozen_draft_and_opens_workspace_lazily(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = _context()
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=context.logical_run_id,
        overlay_version=1,
        interrupt_id="test-stage",
    )
    context = context.model_copy(
        update={"workspace_task_id": reference.task_id, "workspace_overlay_version": 1}
    )
    composition = create_application_permission_profile_composition()
    runtime = SimpleNamespace(store=InMemoryStore())
    await runtime.store.aput(
        ("application", "permission-profile"),
        "current",
        _profile("full_access", 8).storage_value(),
    )
    record = SimpleNamespace(
        generation=context.sandbox_generation,
        network_mode="offline",
        permission_profile_revision=context.permission_profile_revision,
    )
    open_calls: list[dict[str, object]] = []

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
            return ApprovalResumeResolution(
                effective_run_context=context,
                draft_reference=reference,
            )

    class Session:
        managed = SimpleNamespace(record=record, sandbox=object())

        @classmethod
        async def open_task(cls, **kwargs: object):
            open_calls.append(kwargs)
            return cls()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: object) -> bool:
            return False

    monkeypatch.setattr(
        agent_module,
        "get_application_permission_profile_composition",
        lambda: composition,
    )
    monkeypatch.setattr(
        agent_module, "load_api_server_environment", lambda _env: object()
    )
    monkeypatch.setattr(
        agent_module, "load_workspace_control_environment", lambda _env: object()
    )
    monkeypatch.setattr(
        agent_module,
        "load_permission_profile_control_environment",
        lambda _env: object(),
    )
    monkeypatch.setattr(agent_module, "ApprovalStateClient", StateClient)
    monkeypatch.setattr(
        agent_module, "ApiServerWorkspaceClient", lambda _environment: object()
    )
    monkeypatch.setattr(
        agent_module, "AgentRuntimeThreadClient", lambda _environment: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceRuntimeResolver", lambda *_args: object())
    monkeypatch.setattr(agent_module, "ApprovalResumeResolver", ResumeResolver)
    monkeypatch.setattr(
        agent_module, "WorkspaceSandboxLifecycle", lambda **_kwargs: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceSynchronizer", lambda _api: object())
    monkeypatch.setattr(agent_module, "WorkspaceExecutionSession", Session)
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: SimpleNamespace(
        logical_run_id=context.logical_run_id, reference=context.plugin_scope_ref, web_access_enabled=context.web_access_enabled))

    async with agent_module.open_workspace_execution(
        config={
            "configurable": {
                "thread_id": str(context.thread_id),
                "run_id": str(uuid4()),
            }
        },
        runtime=runtime,
    ) as execution:
        assert execution.effective_run_context == context
        assert open_calls == []
        assert execution.session.draft_reference == reference
        resumed = await execution.session.ensure_workspace()
        assert resumed.managed.record is record

    assert len(open_calls) == 1
    assert open_calls[0]["logical_run_id"] == context.logical_run_id
    assert open_calls[0]["draft_reference"] == reference
    assert (
        open_calls[0]["permission_profile_revision"]
        == context.permission_profile_revision
    )
    assert open_calls[0]["network_mode"] == "offline"
