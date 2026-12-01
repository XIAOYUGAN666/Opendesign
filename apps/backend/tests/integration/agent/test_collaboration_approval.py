"""A native HITL pause stays tied to the actual model proposal and logical turn."""

from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from src.agent.approvals.middleware import ApprovalPolicyMiddleware
from src.agent.middleware.runtime.model import CollaborationSamplingMiddleware
from src.agent.subagents.collaboration.service import SubagentService
from src.agent.subagents.collaboration.tasks import MailboxMessage, MessageKind, TaskRepository
from tests.agent.test_run_activity import authority, config
from tests.fixtures.responses.wire import response_for_request
from tests.integration.agent.test_collaboration_sampling import call, response, text


async def test_direct_parent_followup_replaces_old_pause_and_new_call_is_approved(tmp_path):
    store = InMemoryStore()
    journal = TaskRepository(store, coordination_path=tmp_path / "approvals.sqlite")
    await journal.initialize_coordination()
    context = authority().model_copy(update={"permission_profile": "ask_user", "sandbox_network_mode": "offline"})
    root = await journal.register_team(uuid4(), context.workspace_id, context.workspace_binding_version)
    child = await journal.reserve_spawn(root, "child", uuid4(), context.thread_id)
    await journal.commit_spawn(child)
    turn = await journal.reserve_turn(child, context.logical_run_id)
    calls = []
    requests = []

    @tool
    async def execute(command: str):
        """Record the command after approval."""
        calls.append(command)
        return "Recorded"

    def provider(request):
        requests.append(request.content)
        if len(requests) <= 2:
            identity = "old" if len(requests) == 1 else "new"
            proposal = call(f"fc_{identity}", identity, identity)
            proposal.update({"name": "execute", "arguments": f'{{"command":"echo {identity}"}}'})
            data = response(f"resp_{identity}", proposal)
        else:
            assert len(requests) == 3
            data = response("resp_final", text("msg_final", "final_answer", "Complete"))
        return response_for_request(request, data)

    class Authority(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": context.storage_value()}

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        graph = create_agent(
            model, [execute], middleware=[
                Authority(), ApprovalPolicyMiddleware(collaboration=journal),
                CollaborationSamplingMiddleware(journal, turn),
            ], checkpointer=InMemorySaver(), store=store,
        )
        cfg = config(context)
        paused = await graph.ainvoke({"messages": [HumanMessage("Begin")]}, config=cfg, durability="sync")
        interrupt = paused["__interrupt__"][0]
        snapshot = await graph.aget_state(cfg)
        checkpoint = snapshot.config["configurable"]["checkpoint_id"]
        service = SubagentService(journal, None)
        pending, pending_snapshot = await service.observe_child_approval(child, SimpleNamespace(turn=turn), {
            "checkpoint": {"checkpoint_id": checkpoint},
            "tasks": [{"name": "approval", "interrupts": [{"id": interrupt.id, "value": interrupt.value}]}],
            "values": {**snapshot.values, "messages": [m.model_dump(mode="json") for m in snapshot.values["messages"]]},
        })
        assert pending_snapshot.effective_run_context.logical_run_id == turn.logical_turn_id
        assert pending.state == "pending"
        await journal.enqueue(MailboxMessage(uuid4(), root, child, MessageKind.FOLLOWUP, "Use new"))
        stale = await journal.current_approval(turn)
        assert stale.state == "superseded"
        with pytest.raises(ValueError, match="APPROVAL_INTERRUPT_STALE"):
            await journal.claim_approval(pending, substitution=False)
        resume = await journal.claim_approval(stale, substitution=True)
        continued = await graph.ainvoke(Command(
            resume={interrupt.id: {
                "decisions": [{"type": "reject", "message": "Superseded before execution."}],
            }},
            update={"collaboration_approval_resume": str(resume.resume_id)},
        ), config=cfg, durability="sync")
        assert calls == []
        assert b"Use new" in requests[1]
        assert len(continued["__interrupt__"]) == 1
        updated = continued["__interrupt__"][0]
        assert updated.id != interrupt.id
        assert any(
            isinstance(m, ToolMessage) and m.tool_call_id == "old"
            and m.response_metadata["collaboration_superseded"]
            for m in continued["messages"]
        )
        snapshot = await graph.aget_state(cfg)
        checkpoint = snapshot.config["configurable"]["checkpoint_id"]
        pending = await journal.register_approval_pause(turn, checkpoint, (updated.id,), ("new",))
        await journal.claim_approval(pending, substitution=False)
        actual = await graph.ainvoke(Command(
            resume={updated.id: {"decisions": [{"type": "approve"}]}},
        ), config=cfg, durability="sync")
    assert calls == ["echo new"]
    assert actual["messages"][-1].text == "Complete"


async def test_user_approval_before_parent_followup_still_blocks_unadmitted_calls(tmp_path):
    store = InMemoryStore()
    journal = TaskRepository(store, coordination_path=tmp_path / "race.sqlite")
    await journal.initialize_coordination()
    root = await journal.register_team(uuid4(), uuid4(), 1)
    child = await journal.reserve_spawn(root, "child", uuid4(), uuid4())
    sibling = await journal.reserve_spawn(root, "sibling", uuid4(), uuid4())
    await journal.commit_spawn(child)
    await journal.commit_spawn(sibling)
    turn = await journal.reserve_turn(child, uuid4())
    sample = await journal.begin_sample(turn)
    pause = await journal.register_approval_pause(turn, "checkpoint", ("h1",), ("call-first", "call-second"))
    await journal.claim_approval(pause, substitution=False)
    await journal.enqueue(MailboxMessage(uuid4(), root, child, MessageKind.MESSAGE, "status only"))
    await journal.enqueue(MailboxMessage(uuid4(), sibling, child, MessageKind.FOLLOWUP, "lateral"))
    assert (await journal.current_approval(turn)).state == "user_approved"
    assert await journal.admit_tool(sample, "call-first", action_key="a") == "admitted"
    await journal.enqueue(MailboxMessage(uuid4(), root, child, MessageKind.FOLLOWUP, "reconsider"))
    assert (await journal.current_approval(turn)).state == "superseded"
    assert await journal.admit_tool(sample, "call-second", action_key="b") == "superseded"
    assert await journal.admit_tool(sample, "call-first", action_key="a") == "already_admitted"
    batch = await journal.assign_pending(turn)
    fresh = await journal.begin_sample(turn, through=batch.entries[-1].sequence)
    assert await journal.admit_tool(fresh, "fresh-call", action_key="a") == "result_unknown"


async def test_duplicate_recovery_claim_has_a_single_owner(tmp_path):
    import asyncio

    journal = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "recovery.sqlite")
    await journal.initialize_coordination()
    root = await journal.register_team(uuid4(), uuid4(), 1)
    child = await journal.reserve_spawn(root, "child", uuid4(), uuid4())
    await journal.commit_spawn(child)
    turn = await journal.reserve_turn(child, uuid4())
    await journal.begin_sample(turn)
    await journal.register_approval_pause(turn, "checkpoint", ("interrupt",), ("call",))
    await journal.enqueue(MailboxMessage(uuid4(), root, child, MessageKind.FOLLOWUP, "replace"))
    stale = await journal.current_approval(turn)
    claims = await asyncio.gather(
        journal.claim_approval(stale, substitution=True),
        journal.claim_approval(stale, substitution=True),
        return_exceptions=True,
    )
    assert sum(isinstance(item, ValueError) for item in claims) == 1
    assert (await journal.current_approval(turn)).resume_id is not None


async def test_new_id_reconciles_a_confirmed_receipt_after_journal_ack_loss(tmp_path, monkeypatch):
    from dataclasses import replace
    from src.agent.approvals.gate import ExecutionAttemptRepository, ExecutionGate, ExecutionPermit
    from src.agent.approvals.normalizer import ActionNormalizer
    from src.agent.approvals.types import ActionIdentity

    store = InMemoryStore()
    journal = TaskRepository(store, coordination_path=tmp_path / "receipt.sqlite")
    await journal.initialize_coordination()
    workspace = uuid4()
    root = await journal.register_team(uuid4(), workspace, 1)
    turn = await journal.reserve_turn(root, uuid4())
    sample = await journal.begin_sample(turn)
    action = ActionNormalizer().normalize({"name": "execute", "args": {"command": "echo sample"}})
    identity = ActionIdentity(
        logical_run_id=str(turn.logical_turn_id), thread_id=str(turn.thread_id),
        tool_call_id="older", workspace_id=str(workspace), workspace_binding_version=1,
        permission_profile_revision=1, normalized_action_hash=action.normalized_action_hash,
    )
    gate = ExecutionGate(ExecutionAttemptRepository(store))
    calls = 0

    async def record():
        nonlocal calls
        calls += 1
        return "Known"

    async def fail_ack(*_args):
        raise OSError("lost journal acknowledgement")

    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    with monkeypatch.context() as fixture:
        fixture.setattr(journal, "complete_tool", fail_ack)
        with pytest.raises(OSError):
            await gate.dispatch(
                action=action, identity=identity, permit=permit, handler=record, collaboration=(journal, sample),
            )
    assert calls == 1
    other = replace(identity, tool_call_id="newer")
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=other)
    assert await gate.dispatch(
        action=action, identity=other, permit=permit, handler=record, collaboration=(journal, sample),
    ) == "Known"
    assert calls == 2
