from uuid import uuid4

import pytest
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.approval.interrupts import ApprovalInterruptPayload
from app.agent.run_context import EffectiveRunContext


class Model(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_official_hitl_keeps_original_arguments_and_rejects_without_execution(
    decision,
):
    calls = []

    @tool
    def execute(command: str) -> str:
        """Record a harmless test action."""
        calls.append(command)
        return "done"

    original = {
        "id": "effect-1",
        "name": "execute",
        "args": {"command": "echo result"},
        "type": "tool_call",
    }

    class FrozenContext(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": context.storage_value()}

    graph = create_agent(
        Model(
            responses=[
                AIMessage(content="", tool_calls=[original]),
                AIMessage(content="finished"),
            ]
        ),
        tools=[execute],
        middleware=[FrozenContext(), ApprovalPolicyMiddleware()],
        checkpointer=InMemorySaver(),
        store=InMemoryStore(),
    )
    thread = uuid4()
    config = {"configurable": {"thread_id": str(thread)}}
    context = EffectiveRunContext(
        web_access_enabled=False,
        thread_id=thread,
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )
    first = await graph.ainvoke(
        {"messages": [{"role": "user", "content": "run action"}]}, config
    )
    interrupt = first["__interrupt__"][0]
    payload = ApprovalInterruptPayload.model_validate(interrupt.value)
    assert payload.actions[0].tool_call_id == "effect-1"
    assert "command" not in interrupt.value["action_requests"][0]["args"]
    assert set(interrupt.value) == {"action_requests", "review_configs"}
    assert calls == []
    checkpoint = await graph.aget_state(config)
    assert checkpoint.values["messages"][-1].tool_calls[0]["args"] == original["args"]
    final = await graph.ainvoke(
        Command(resume={interrupt.id: {"decisions": [{"type": decision}]}}), config
    )
    assert calls == (["echo result"] if decision == "approve" else [])
    assert not final.get("pending_permission_actions")
    assert final["effective_run_context"] == context.storage_value()


@pytest.mark.asyncio
async def test_thread_grant_is_server_issued_and_applies_to_next_exact_action():
    from types import SimpleNamespace
    from app.agent.approval_state import (
        PendingApprovalSnapshot,
        PendingApprovalInterrupt,
    )
    from app.agent.params.middleware.approval.interrupts import (
        ApprovalInterruptResponse,
    )
    from app.security.approval_resume import (
        ApprovalResumeCoordinator,
        ApprovalResumeError,
    )

    thread = uuid4()
    context = EffectiveRunContext(
        web_access_enabled=False,
        thread_id=thread,
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )
    calls = []

    @tool
    def execute(command: str) -> str:
        """Record an exact harmless action."""
        calls.append(command)
        return "done"

    class FrozenContext(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": context.storage_value()}

    graph = create_agent(
        Model(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": name,
                            "name": "execute",
                            "args": {"command": "echo repeated"},
                        }
                    ],
                )
                for name in ("first", "second")
            ]
            + [AIMessage(content="done")]
        ),
        tools=[execute],
        middleware=[FrozenContext(), ApprovalPolicyMiddleware()],
        checkpointer=InMemorySaver(),
        store=InMemoryStore(),
    )
    config = {"configurable": {"thread_id": str(thread)}}
    first = await graph.ainvoke(
        {"messages": [{"role": "user", "content": "repeat"}]}, config
    )
    interrupted = first["__interrupt__"][0]
    state = (await graph.aget_state(config)).values
    snapshot = PendingApprovalSnapshot(
        thread,
        context,
        (
            PendingApprovalInterrupt(
                interrupted.id,
                ApprovalInterruptPayload.model_validate(interrupted.value),
            ),
        ),
        pending_actions=tuple(state["pending_permission_actions"]),
    )

    async def read_pending(_):
        return snapshot

    coordinator = ApprovalResumeCoordinator(SimpleNamespace(read_pending=read_pending))
    with pytest.raises(ApprovalResumeError, match="APPROVAL_RESPONSE_INVALID"):
        await coordinator.validate_and_claim(
            thread,
            {
                interrupted.id: ApprovalInterruptResponse(
                    decisions=[{"type": "reject"}], grant_requests=["first"]
                )
            },
        )
    claim = await coordinator.validate_and_claim(
        thread,
        {
            interrupted.id: ApprovalInterruptResponse(
                decisions=[{"type": "approve"}], grant_requests=["first"]
            )
        },
    )
    assert len(claim.grants) == 1
    assert claim.grants[0]["sourceInterruptId"] == interrupted.id
    final = await graph.ainvoke(
        Command(
            resume={
                interrupted.id: claim.responses[interrupted.id].official_response()
            },
            update={"thread_approval_grants": list(claim.grants)},
        ),
        config,
    )
    assert not final.get("__interrupt__")
    assert calls == ["echo repeated", "echo repeated"]
    assert final["thread_approval_grants"] == list(claim.grants)
