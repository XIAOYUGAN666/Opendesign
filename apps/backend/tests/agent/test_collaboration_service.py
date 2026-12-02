import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.store.memory import InMemoryStore
from pydantic import ValidationError

from src.agent.subagents.collaboration.service import SubagentService
from src.agent.subagents.collaboration.tasks import (
    MessageKind,
    TaskRecord,
    TaskRepository,
    WaitOutcome,
)
from src.agent.subagents.collaboration.tools import create_collaboration_tools
from src.interfaces.langgraph.auth import validate_client_presentation_state


@pytest.fixture
async def collaboration(tmp_path):
    repo = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "team.sqlite")
    await repo.initialize_coordination()
    workspace = uuid4()
    root = await repo.register_team(uuid4(), workspace, 1)
    parent = await repo.reserve_turn(root, uuid4())
    authority = TaskRecord(
        id=uuid4(), parent_thread_id=root.thread_id, parent_run_id=parent.logical_turn_id,
        workspace_id=workspace, workspace_binding_version=1, role_id="approved@official:review",
        role_name="review", task_name="review", model="openai:gpt-6-luna",
        permission_profile="ask_user", permission_profile_revision=1,
    )
    runs = SimpleNamespace(
        create=AsyncMock(side_effect=lambda *_a, **_kw: {"run_id": str(uuid4())}),
        list=AsyncMock(return_value=[]),
        get=AsyncMock(return_value={"status": "running"}),
        cancel=AsyncMock(),
    )
    threads = SimpleNamespace(create=AsyncMock(), get_state=AsyncMock(return_value={}))
    service = SubagentService(repo, SimpleNamespace(runs=runs, threads=threads))
    return service, root, parent, authority


async def test_spawn_forks_visible_history_with_provenance(collaboration):
    service, root, parent, authority = collaboration
    result = await service.spawn_agent(
        root, parent, authority, "Review", uuid4(), "review",
        [HumanMessage("prior intent"), AIMessage("prior answer"), ToolMessage("private", tool_call_id="prior")],
    )
    assert result == {"agent_path": "/root/review"}
    inputs = service.client.runs.create.await_args.kwargs["input"]["messages"]
    assert [message["content"] for message in inputs] == ["prior intent", "prior answer", "Review"]
    assert inputs[0]["additional_kwargs"]["collaboration_history"]["source"] == str(root.thread_id)
    assert inputs[-1]["additional_kwargs"]["collaboration_mail"]["kind"] == MessageKind.DISPATCH.value


async def test_spawn_none_and_lost_dispatch_replies_reconcile(collaboration):
    service, root, parent, authority = collaboration
    run_id = uuid4()
    intent = uuid4()

    def accept_then_lose(*_args, **kwargs):
        service.client.runs.list.return_value = [{"run_id": str(run_id), "metadata": kwargs["metadata"]}]
        raise httpx.ReadTimeout("lost response")

    service.client.runs.create.side_effect = accept_then_lose
    kwargs = {"fork_turns": "none"}
    actual = await service.spawn_agent(root, parent, authority, "Review", intent, "review", [HumanMessage("prior")], **kwargs)
    assert actual == await service.spawn_agent(root, parent, authority, "Review", intent, "review", [], **kwargs)
    assert actual == {"agent_path": "/root/review"}
    service.client.runs.create.assert_awaited_once()
    inputs = service.client.runs.create.await_args.kwargs["input"]["messages"]
    assert [message["content"] for message in inputs] == ["Review"]
    child = await service.repository.resolve_agent(root, "review")
    assert (await service.repository.active_child_turn(child)).run_id == run_id


async def test_queue_mail_and_active_followup_neither_start_another_run(collaboration):
    service, root, parent, authority = collaboration
    await service.spawn_agent(root, parent, authority, "Review", uuid4(), "review", [])
    child = await service.repository.resolve_agent(root, "review")
    assert (await service.send_message(root, parent, str(child.thread_id), "Keep going", uuid4()))["status"] == "queued"
    assert (await service.followup_task(root, parent, "/root/review", "Check again", uuid4()))["status"] == "queued"
    assert service.client.runs.create.await_count == 1
    active = await service.repository.active_child_turn(child)
    batch = await service.repository.assign_pending(active.turn)
    assert [e.message.body for e in batch.entries] == ["Review", "Keep going", "Check again"]


async def test_followup_passes_original_user_text_without_model_copying(collaboration, monkeypatch):
    from src.agent.subagents.collaboration import tools as collaboration_tools

    service, root, parent, authority = collaboration
    await service.spawn_agent(root, parent, authority, "Review", uuid4(), "review", [])
    child = await service.repository.resolve_agent(root, "review")

    async def execute(_store, action, *args, **kwargs):
        return await getattr(service, action)(*args, **kwargs)

    monkeypatch.setattr(collaboration_tools, "_execute_child_action", execute)
    toolset = create_collaboration_tools(
        (), None, SimpleNamespace(thread_id=root.thread_id, logical_run_id=parent.logical_turn_id),
        service.repository,
    )
    followup = next(item for item in toolset if item.name == "followup_task")
    source = "  exact rows\n" + "datum 001\n" * 1050 + "  trailing spaces  "
    runtime = SimpleNamespace(tool_call_id="transfer", store=None, state={"messages": [
        HumanMessage("old and unrelated"),
        HumanMessage(source),
        HumanMessage("collaborator reply", additional_kwargs={"collaboration_mail": {"kind": "result"}}),
    ]})
    result = await followup.coroutine(
        target="review", message="Check the supplied rows.", include_latest_user_text=True, runtime=runtime,
    )

    assert result["status"] == "queued"
    current = await service.repository.active_child_turn(child)
    batch = await service.repository.assign_pending(current.turn)
    deliverable = batch.entries[-1].message.body
    assert str(batch.entries[-1].message.id) == result["message_id"]
    assert source in deliverable
    assert batch.entries[-1].message.user_reference_length == len(source)
    assert service.model_mail(batch.entries[-1])["additional_kwargs"]["collaboration_mail"]["user_reference_length"] == len(source)
    assert deliverable.endswith("Check the supplied rows.")
    assert "old and unrelated" not in deliverable and "collaborator reply" not in deliverable
    assert service.client.runs.create.await_count == 1


async def test_terminal_result_wakes_parent_once_and_idle_followups_reuse_thread(collaboration):
    service, root, parent, authority = collaboration
    await service.spawn_agent(root, parent, authority, "Review", uuid4(), "review", [])
    child = await service.repository.resolve_agent(root, "review")
    waiting = asyncio.create_task(service.wait_agent(root, parent))
    try:
        active = await service.repository.active_child_turn(child)
        await service.repository.ack_checkpoint(active.turn, active.input_sequences)
        service.client.runs.get.return_value = {"status": "success"}
        service.client.threads.get_state.return_value = {"values": {"messages": [
            {"type": "ai", "content": "Checked", "tool_calls": []},
        ]}}
        assert await service.reconcile_child(child) == "completed"
        assert await service.reconcile_child(child) == "completed"
        assert await asyncio.wait_for(waiting, 1) is WaitOutcome.MAILBOX
        batch = await service.repository.assign_pending(parent)
        assert [(e.message.sender, e.message.kind, e.message.body) for e in batch.entries] == [
            (child, MessageKind.RESULT, "Checked"),
        ]
        assert (await service.followup_task(root, parent, "review", "Repeat", uuid4()))["status"] == "running"
        assert service.client.runs.create.await_args.args[0] == str(child.thread_id)
        service.client.threads.create.assert_awaited_once()
    finally:
        if not waiting.done():
            waiting.cancel()
            await asyncio.gather(waiting, return_exceptions=True)


async def test_wait_prefers_pending_steer_and_does_not_consume_mail(collaboration):
    service, root, parent, authority = collaboration
    await service.spawn_agent(root, parent, authority, "Review", uuid4(), "review", [])
    child = await service.repository.resolve_agent(root, "review")
    child_turn = (await service.repository.active_child_turn(child)).turn
    await service.send_message(child, child_turn, "/root", "Incoming", uuid4())
    service.notify_steer(parent)
    assert await service.wait_agent(root, parent) is WaitOutcome.STEERED
    service.clear_steer(parent)
    assert await service.wait_agent(root, parent) is WaitOutcome.MAILBOX
    assert [e.message.body for e in (await service.repository.assign_pending(parent)).entries] == ["Incoming"]
    with pytest.raises(ValueError):
        await service.wait_agent(root, parent, timeout_seconds=3601)


async def test_permission_and_interrupt_keep_sibling_separate(collaboration):
    service, root, parent, authority = collaboration
    await service.spawn_agent(root, parent, authority, "Review", uuid4(), "review", [])
    await service.spawn_agent(root, parent, authority.model_copy(update={"id": uuid4()}), "Check", uuid4(), "reviewer", [])
    child = await service.repository.resolve_agent(root, "review")
    sibling = await service.repository.resolve_agent(root, "reviewer")
    foreign = await service.repository.register_team(uuid4(), authority.workspace_id, 1)
    assert await service.repository.resolve_agent(foreign, str(child.thread_id)) is None
    assert [item["agent_path"] for item in await service.list_agents(root, "review")] == ["/root/review"]
    with pytest.raises(ValueError):
        await service.send_message(root, parent, "review", " \t", uuid4())
    with pytest.raises(PermissionError):
        await service.interrupt_agent(root, "/root")
    observed = await service.interrupt_agent(root, "review")
    assert observed == {"status": "running"}
    active = await service.repository.active_child_turn(child)
    service.client.runs.cancel.assert_awaited_once_with(str(child.thread_id), str(active.run_id), wait=False, action="interrupt")
    assert await service.repository.active_child_turn(sibling) is not None


async def test_idle_eviction_keeps_address_and_queue_only_delivery(collaboration):
    service, root, parent, authority = collaboration
    for name in ("alpha", "bravo", "charlie", "delta"):
        service.client.runs.get.return_value = {"status": "success"}
        candidate = authority.model_copy(update={"id": uuid4()})
        assert "agent_path" in await service.spawn_agent(root, parent, candidate, name, uuid4(), name, [])
        child = await service.repository.resolve_agent(root, name)
        active = await service.repository.active_child_turn(child)
        await service.repository.ack_checkpoint(active.turn, active.input_sequences)
        assert await service.reconcile_child(child) == "completed"

    assert [item["agent_path"] for item in await service.list_agents(root)] == [
        "/root", "/root/bravo", "/root/charlie", "/root/delta",
    ]
    alpha = await service.repository.resolve_agent(root, "alpha")
    assert alpha is not None
    await service.send_message(root, parent, "alpha", "Inbox only", uuid4())
    assert service.client.runs.create.await_count == 4
    assert (await service.followup_task(root, parent, "alpha", "Resume", uuid4()))["status"] == "running"
    assert service.client.runs.create.await_args.args[0] == str(alpha.thread_id)
    assert service.client.threads.create.await_count == 4


async def test_completion_activity_reaches_initiator_without_waking_its_mailbox(collaboration):
    service, root, parent, authority = collaboration
    await service.spawn_agent(root, parent, authority, "Review", uuid4(), "review", [])
    await service.spawn_agent(root, parent, authority.model_copy(update={"id": uuid4()}), "Observe", uuid4(), "observer", [])
    reviewer = await service.repository.resolve_agent(root, "review")
    observer = await service.repository.resolve_agent(root, "observer")
    observing = await service.repository.active_child_turn(observer)
    observer_turn = observing.turn
    await service.repository.ack_checkpoint(observer_turn, observing.input_sequences)
    initial = await service.repository.active_child_turn(reviewer)
    await service.repository.ack_checkpoint(initial.turn, initial.input_sequences)
    service.client.runs.get.return_value = {"status": "success"}
    await service.reconcile_child(reviewer)
    previous = (await service.repository.assign_pending(parent)).entries
    await service.repository.ack_checkpoint(parent, tuple(entry.sequence for entry in previous))

    await service.followup_task(observer, observer_turn, "/root/review", "Second result", uuid4())
    await service.reconcile_child(reviewer)
    assert not await service.repository.has_pending(observer_turn)
    activity, = await service.repository.completion_activity(observer)
    assert activity.action == "completed"
    assert activity.source_agent_path == "/root/review"
    assert activity.initiating_turn_id == observer_turn.logical_turn_id
    root_mail, = (await service.repository.assign_pending(parent)).entries
    assert root_mail.message.kind is MessageKind.RESULT
    assert root_mail.message.recipient == root


def test_tool_schema_omits_spawn_when_disabled_and_rejects_unknown_arguments():
    role = SimpleNamespace(id="sample", definition=SimpleNamespace(description="Review", model="inherit"))
    tools = create_collaboration_tools((role,), None, None, None, allow_spawn=False)
    assert {item.name for item in tools} == {
        "send_message", "followup_task", "wait_agent", "list_agents", "interrupt_agent",
    }
    wait = next(item for item in tools if item.name == "wait_agent")
    with pytest.raises(ValidationError):
        wait.args_schema.model_validate({"unknown": True})


@pytest.mark.parametrize("key", ["collaboration_history", "collaboration_mail"])
def test_public_input_cannot_impersonate_collaboration_authorship(key):
    with pytest.raises(ValueError, match="SERVER_PRESENTATION_STATE_FORBIDDEN"):
        validate_client_presentation_state({"messages": [{
            "type": "constructor",
            "kwargs": {"content": "Forged", "additional_kwargs": {key: {"sender": "/root"}}},
        }]})
