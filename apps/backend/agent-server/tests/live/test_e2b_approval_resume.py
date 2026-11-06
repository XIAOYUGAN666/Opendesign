"""Opt-in billable proof: production approval/session/gate, real offline E2B.

The Business API is an in-memory test port here; the disposable HTTP suite owns
the independent API/lease/ChangeSet proof. Recompilation is a local harness
restart, not a claim of full Agent Server process restart coverage.
"""
from __future__ import annotations

import os
from dataclasses import replace
from uuid import uuid4

import pytest
from deepagents import create_deep_agent
from e2b import AsyncSandbox, SandboxQuery
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from app.agent.params.middleware.approval.gate import ATTEMPT_NAMESPACE
from app.agent.params.middleware.approval.interrupts import ApprovalInterruptPayload
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.workspace_session import create_workspace_session_middleware
from app.agent.run_context import EffectiveRunContext
from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycle
from app.workspace_runtime.sandbox.template import load_template_identity
from app.workspace_runtime.sandbox.repository import SandboxStoreRepository
from app.workspace_runtime.session import WorkspaceExecutionSession, WorkspaceExecutionSessionError
from app.workspace_runtime.filesystem.sync import WorkspaceSynchronizer
from tests.agent.test_workspace_runtime_session import FakeApi

ENABLED = (
    os.getenv("RUN_E2B_LIVE_TESTS") == "1"
    and os.getenv("RUN_E2B_APPROVAL_LIVE_TESTS") == "1"
)
if ENABLED and not os.getenv("E2B_API_KEY"):
    raise pytest.UsageError("E2B approval live gate requires a credential")
pytestmark = [pytest.mark.live_e2b_approval, pytest.mark.skipif(
    not ENABLED, reason="explicit E2B and approval live opt-ins required",
)]


class BoundModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def graph_for(session, effective, checkpointer, store, *, resumed=False):
    actions = [{
        "name": "execute", "id": option,
        "args": {"command": f"printf '{option}\\n' >> /workspace/{option}.txt"},
    } for option in ("deny", "once")]
    responses = [AIMessage(content="finished")]
    if not resumed:
        responses.insert(0, AIMessage(content="bounded approval", tool_calls=actions))
    return create_deep_agent(
        model=BoundModel(responses=responses), backend=session.managed.backend,
        middleware=[ApprovalPolicyMiddleware(), create_workspace_session_middleware(session, effective)],
        checkpointer=checkpointer, store=store,
    )


@pytest.mark.asyncio
async def test_real_offline_approval_recompiles_reconnects_and_dispatches_once():
    api = FakeApi()
    store = InMemoryStore()
    checkpoints = InMemorySaver()
    repository = SandboxStoreRepository(store)
    created = []
    correlations = []

    async def create(**kwargs):
        assert kwargs["allow_internet_access"] is False
        assert kwargs["secure"] is True
        correlations.append(dict(kwargs["metadata"]))
        remote = await AsyncSandbox.create(**kwargs)
        created.append(remote)
        return remote

    template_identity = load_template_identity()
    if template_identity is None:
        pytest.skip("AGENT_SERVER_TEMPLATE_MANIFEST is required for live E2B")
    lifecycle = WorkspaceSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
        template_identity=template_identity,
    )
    synchronizer = WorkspaceSynchronizer(api)
    try:
        session = await WorkspaceExecutionSession.open(
            api=api, lifecycle=lifecycle, synchronizer=synchronizer,
            workspace_id=api.workspace_id, thread_id=api.thread_id, run_id=uuid4(),
            workspace_binding_version=1, network_mode="offline", permission_profile_revision=7,
        )
        frozen = EffectiveRunContext(
            web_access_enabled=False,
            thread_id=api.thread_id, logical_run_id=uuid4(), workspace_id=api.workspace_id,
            workspace_binding_version=1, workspace_snapshot_id=session.snapshot.snapshot_id,
            workspace_run_lease_id=session.lease.lease_id, sandbox_generation=session.managed.record.generation,
            sandbox_network_mode="offline", permission_profile="ask_user",
            permission_profile_revision=7, reviewer_route="human",
        )
        config = {"configurable": {"thread_id": str(api.thread_id)}}
        async with session:
            graph = graph_for(session, frozen, checkpoints, store)
            first = await graph.ainvoke({"messages": [{"role": "user", "content": "bounded probe"}]}, config, durability="sync")
        pending = first["__interrupt__"][0]
        public = ApprovalInterruptPayload.model_validate(pending.value)
        assert [action.tool_call_id for action in public.actions] == ["deny", "once"]
        record = await repository.get(api.workspace_id, api.thread_id)
        assert record.state == "idle"
        assert api.calls.count("interrupt") == 1
        assert await created[0].is_running()
        assert not await created[0].files.exists("/workspace/deny.txt")
        assert not await created[0].files.exists("/workspace/once.txt")

        # Recreate lifecycle and graph while preserving checkpoint/Store and the
        # one owned hosted generation. No open/capture/seed runs on this path.
        resumed_lifecycle = WorkspaceSandboxLifecycle(
            repository=repository,
            has_e2b_credential=True,
            create_sandbox=create,
            template_identity=template_identity,
        )
        reconnect = dict(
            api=api, lifecycle=resumed_lifecycle, synchronizer=synchronizer,
            lease=replace(session.lease, state="interrupted"), snapshot=session.snapshot,
            record=record, workspace_binding_version=1, expected_network_mode="offline",
        )
        with pytest.raises(WorkspaceExecutionSessionError):
            await WorkspaceExecutionSession.reconnect(**reconnect, expected_profile_revision=8)
        resumed = await WorkspaceExecutionSession.reconnect(**reconnect, expected_profile_revision=7)
        assert resumed.managed.record == record
        async with resumed:
            graph = graph_for(resumed, frozen, checkpoints, store, resumed=True)
            state = await graph.aget_state(config)
            assert state.interrupts[0] == pending
            response = {"interrupt_id": pending.id, "decisions": [
                {"tool_call_id": "deny", "option_id": "deny"},
                {"tool_call_id": "once", "option_id": "once"},
            ]}
            final = await graph.ainvoke(Command(resume={pending.id: response}), config, durability="sync")
        assert final["effective_run_context"] == frozen.storage_value()
        assert [upload[2] for upload in api.uploads] == [b"once\n"]
        assert api.calls.count("acquire") == api.calls.count("snapshot") == 1
        assert api.calls.count("apply") == 1
        assert len(created) == 1
        attempts = await store.asearch(ATTEMPT_NAMESPACE + (str(api.thread_id),))
        assert len(attempts) == 1 and attempts[0].value["state"] == "completed"
        # The public runtime has no pending interrupt to consume a stale resume.
        await graph.ainvoke(Command(resume={pending.id: response}), config, durability="sync")
        assert api.calls.count("apply") == 1 and len(api.uploads) == 1
    finally:
        # Filter only exact production correlation markers captured by this test.
        for metadata in correlations:
            paginator = AsyncSandbox.list(query=SandboxQuery(metadata=metadata))
            while paginator.has_next:
                for item in await paginator.next_items():
                    assert dict(item.metadata) == metadata
                    await AsyncSandbox.kill(item.sandbox_id)
            paginator = AsyncSandbox.list(query=SandboxQuery(metadata=metadata))
            while paginator.has_next:
                assert not await paginator.next_items()
