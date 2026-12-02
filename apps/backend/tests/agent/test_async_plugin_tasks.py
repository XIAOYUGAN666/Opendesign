import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.store.memory import InMemoryStore

from src.agent.subagents.collaboration.service import SubagentService
from src.agent.subagents.collaboration.tasks import (
    TaskRecord,
    TaskRepository,
    delegated_messages,
)


def _running_task():
    return TaskRecord(
        id=uuid4(), parent_thread_id=uuid4(), parent_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, role_id="knowledge-researcher", role_name="knowledge-researcher",
        task_name="Inspect", model="openai:gpt-6-luna", permission_profile="ask_user",
        permission_profile_revision=1, run_id=uuid4(), status="running",
    )


async def test_slow_child_reconciliation_does_not_block_another_child(monkeypatch):
    slow, fast = SimpleNamespace(thread_id=uuid4()), SimpleNamespace(thread_id=uuid4())
    release_slow, fast_done = asyncio.Event(), asyncio.Event()
    repository = SimpleNamespace(
        pollable_children=AsyncMock(return_value=[slow, fast]),
        active_child_turn=AsyncMock(return_value=object()),
    )
    service = SubagentService(repository, None)

    async def reconcile(child):
        if child == slow:
            await release_slow.wait()
        else:
            fast_done.set()

    monkeypatch.setattr(service, "reconcile_child", reconcile)
    ticking = asyncio.create_task(service.tick_children())
    try:
        async with asyncio.timeout(1):
            await fast_done.wait()
        assert not ticking.done()
    finally:
        release_slow.set()
        await ticking


async def test_wait_joins_the_child_without_polling_or_holding_the_parent_lock():
    task = _running_task()
    repository = TaskRepository(InMemoryStore())
    await repository.save(task)
    entered, finished = asyncio.Event(), asyncio.Event()

    async def join(thread_id, run_id):
        assert (thread_id, run_id) == (str(task.id), str(task.run_id))
        entered.set()
        await finished.wait()

    runs = SimpleNamespace(
        get=AsyncMock(side_effect=lambda *_: {"status": "success" if finished.is_set() else "running"}),
        join=AsyncMock(side_effect=join),
    )
    threads = SimpleNamespace(get_state=AsyncMock(return_value={
        "values": {"messages": [{"type": "ai", "id": "delivery", "content": "Verified"}]},
    }))
    service = SubagentService(repository, SimpleNamespace(runs=runs, threads=threads))
    waiting = asyncio.create_task(service.check_knowledge(task.parent_thread_id, task.id, wait_seconds=2))
    try:
        async with asyncio.timeout(1):
            await entered.wait()
            async with repository.lock(task.parent_thread_id):
                finished.set()
        assert (await waiting)["result"] == "Verified"
    finally:
        if not waiting.done():
            waiting.cancel()
            await asyncio.gather(waiting, return_exceptions=True)
    assert runs.join.await_count == 1
    assert runs.get.await_count == 2


async def test_wait_timeout_leaves_the_child_running():
    task = _running_task()
    repository = TaskRepository(InMemoryStore())
    await repository.save(task)

    async def join(*_):
        await asyncio.Event().wait()

    runs = SimpleNamespace(get=AsyncMock(return_value={"status": "running"}), join=AsyncMock(side_effect=join))
    service = SubagentService(repository, SimpleNamespace(runs=runs))

    result = await service.check_knowledge(task.parent_thread_id, task.id, wait_seconds=0.05)

    assert result["status"] == "running"
    assert await repository.read(task.parent_thread_id, task.id) == task
    runs.join.assert_awaited_once()


async def test_role_mentions_preserve_the_parents_multi_role_scheduling_decision():
    from langchain.agents.middleware import ModelRequest, ModelResponse
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel

    from src.agent.subagents.collaboration.mentions import RoleMentionMiddleware

    message = HumanMessage(
        ":subagent[Research]{name=knowledge-researcher} "
        ":subagent[Rhino]{name=rhino@official:rhino-modeler} "
        "Research the connection first, then model it.",
    )
    middleware = RoleMentionMiddleware([
        SimpleNamespace(id="knowledge-researcher"), SimpleNamespace(id="rhino@official:rhino-modeler"),
    ])
    request = ModelRequest(model=FakeMessagesListChatModel(responses=[]), messages=[message],
                           tools=[], state={"messages": [message]})
    response = ModelResponse(result=[AIMessage(content="Which source should I use?")])

    async def ask_model(projected):
        assert "knowledge-researcher" in projected.system_message.text
        return response

    assert await middleware.awrap_model_call(request, ask_model) is response


def test_fork_shares_visible_conversation_only_and_isolated_launch_is_empty():
    history = [
        SystemMessage("internal"),
        HumanMessage("user request"),
        AIMessage(content=[{"type": "reasoning", "reasoning": "private"}, {"type": "text", "text": "summary"}]),
        ToolMessage("call details", tool_call_id="call", artifact={"raw": "secret"}),
    ]
    assert delegated_messages(history, "inspect", mode="fork") == [
        {"role": "user", "content": "user request"},
        {"role": "assistant", "content": "summary"},
        {"role": "user", "content": "inspect"},
    ]
    assert delegated_messages(history, "inspect", mode="isolated") == [
        {"role": "user", "content": "inspect"},
    ]


async def test_quota_distinguishes_parent_and_keeps_terminal_history():
    store = TaskRepository(InMemoryStore())
    parent, other, workspace = uuid4(), uuid4(), uuid4()

    def task(thread: UUID):
        return TaskRecord(
            id=uuid4(), parent_thread_id=thread, parent_run_id=uuid4(), workspace_id=workspace,
            workspace_binding_version=1, role_id="rhino@official:rhino-inspector",
            role_name="rhino-inspector", task_name="Inspect", model="openai:gpt-6-luna",
            permission_profile="ask_user", permission_profile_revision=1,
        )

    first = [task(parent) for _ in range(4)]
    for value in first:
        assert await store.reserve(value)
    assert not await store.reserve(task(parent))
    assert await store.reserve(task(other))
    await store.save(first[0].model_copy(update={"status": "completed"}))
    assert await store.reserve(task(parent))
    assert (await store.read(parent, first[0].id)).status == "completed"
    assert await store.read(other, first[0].id) is None


async def test_check_reuses_complete_knowledge_delivery_in_the_owning_thread():
    parent, other = uuid4(), uuid4()
    task = TaskRecord(
        id=uuid4(), parent_thread_id=parent, parent_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, role_id="knowledge-researcher", role_name="knowledge-researcher",
        task_name="Read limits", model="openai:gpt-6-luna",
        permission_profile="ask_user", permission_profile_revision=1, status="completed",
    )
    facts = [{"item_id": name, "claim": name, "value": value, "evidence_ids": ["a" * 64]}
             for name, value in (("overview", 3), ("table", 12))]
    full = {"kind": "knowledge_delivery", "outcome": "complete", "stop_reason": "evidence_complete", "items": facts}
    preview = full | {"items": facts[:1], "outcome": "partial", "stop_reason": "delivery_budget"}
    get_state = AsyncMock(return_value={"values": {
        "structured_response": preview, "full_knowledge_delivery": full,
    }})
    repository = TaskRepository(InMemoryStore())
    await repository.save(task)
    service = SubagentService(repository, SimpleNamespace(threads=SimpleNamespace(get_state=get_state)))

    assert (await service.check_knowledge(other, task.id, item_ids=["table"]))["status"] == "taskNotFound"
    get_state.assert_not_awaited()
    assert (await service.check_knowledge(parent, task.id))["knowledge_delivery"]["items"] == facts[:1]
    result = await service.check_knowledge(parent, task.id, item_ids=["table"], offset=0)
    assert [item["value"] for item in result["knowledge_delivery"]["items"]] == [12]
    assert result["knowledge_delivery"]["next_offset"] is None

async def test_records_and_reports_knowledge_delivery_once():
    task = TaskRecord(
        id=uuid4(), parent_thread_id=uuid4(), parent_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, role_id="knowledge-researcher", role_name="knowledge-researcher",
        task_name="Find the table", model="openai:gpt-6-luna", permission_profile="ask_user",
        permission_profile_revision=1,
    )
    repository = TaskRepository(InMemoryStore())
    client = SimpleNamespace(
        runs=SimpleNamespace(create=AsyncMock(return_value={"run_id": str(uuid4())}),
                             get=AsyncMock(return_value={"status": "success"})),
        threads=SimpleNamespace(create=AsyncMock(), get_state=AsyncMock(return_value={"values": {
            "structured_response": {"kind": "knowledge_delivery", "outcome": "partial", "items": [{}], "gaps": [{}]},
            "messages": [{"id": "first-delivery", "type": "ai", "content": "Table checked"}],
        }})),
    )
    service = SubagentService(repository, client)
    history = [
        HumanMessage("Look up an earlier document."),
        ToolMessage("private evidence", tool_call_id="call"),
        HumanMessage(content=[{"type": "text", "text": "Give me the limit."}]),
    ]
    first = await service.start_knowledge(task, history, "Find the entire table.")
    assert first.events[-1].text == "Find the entire table."
    assert client.runs.create.await_args.kwargs["input"]["messages"] == [{
        "role": "user", "content": "Find the entire table.", "id": first.events[-1].message_id,
        "additional_kwargs": {"knowledge_user_request": "Give me the limit."},
    }]
    review = repository.review_writer(first)
    await review("Check the units.")
    await service.check_knowledge(task.parent_thread_id, task.id)
    await service.check_knowledge(task.parent_thread_id, task.id)
    await review("A late event from the previous run.")
    recorded = await repository.read(task.parent_thread_id, task.id)
    assert [(event.action, event.text) for event in recorded.events] == [
        ("started", "Find the entire table."), ("reviewing", "Check the units."),
        ("completed", "1 项核验结论，1 项待核实"), ("reported", None),
    ]
    assert recorded.events[-1].message_id == "first-delivery"


async def test_current_knowledge_task_is_joined_before_the_parent_model_answers():
    import json

    from langchain.agents import create_agent
    from langchain.agents.middleware import AgentMiddleware, ModelResponse
    from langchain.tools import ToolRuntime, tool
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel

    from src.agent.subagents.collaboration.mentions import WaitForKnowledgeTasks

    task_id = uuid4()
    waits = []

    @tool
    async def start_knowledge_task(role_id: str) -> dict:
        """Launch the requested role."""
        return {"task_id": str(task_id), "role": role_id, "status": "running"}

    @tool
    async def wait_knowledge_task(task_id: UUID, timeout_seconds: float, runtime: ToolRuntime) -> ToolMessage:
        """Read the authoritative task outcome after a bounded wait."""
        waits.append((task_id, timeout_seconds))
        return ToolMessage(
            json.dumps({"id": str(task_id), "status": "running"}) if len(waits) == 1 else "verified evidence",
            tool_call_id=runtime.tool_call_id,
            response_metadata={"knowledgeAsyncTaskId": str(task_id)} if len(waits) == 2 else {},
        )

    class ScriptedParent(AgentMiddleware):
        async def awrap_model_call(self, request, handler):
            if not any(isinstance(message, ToolMessage) for message in request.messages):
                return ModelResponse(result=[AIMessage(content="", tool_calls=[{
                    "name": "start_knowledge_task", "id": "launch", "args": {"role_id": "knowledge-researcher"},
                }])])
            assert request.messages[-1].content == "verified evidence"
            return ModelResponse(result=[AIMessage(content="Answer with sources")])

    agent = create_agent(
        FakeMessagesListChatModel(responses=[]),
        tools=[start_knowledge_task, wait_knowledge_task],
        middleware=[WaitForKnowledgeTasks(), ScriptedParent()],
    )
    state = await agent.ainvoke({"messages": [HumanMessage("Find the relevant table")]})
    assert waits == [(task_id, 120), (task_id, 120)]
    assert state["messages"][-1].content == "Answer with sources"
