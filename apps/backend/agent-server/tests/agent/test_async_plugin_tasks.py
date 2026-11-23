from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.store.memory import InMemoryStore

from app.agent.plugin_runtime.subagents.service import SubagentService
from app.agent.plugin_runtime.subagents.tasks import (
    SERVER_LIFETIME,
    TaskRecord,
    TaskRepository,
    delegated_messages,
)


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


async def test_restart_requires_continue_before_reviewing_the_original_interrupt():
    task = TaskRecord(
        id=uuid4(), parent_thread_id=uuid4(), parent_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, role_id="rhino@official:rhino-modeler",
        role_name="rhino-modeler", task_name="Create a test solid", model="openai:gpt-6-luna",
        permission_profile="ask_user", permission_profile_revision=1,
        server_lifetime=uuid4(), run_id=uuid4(), status="waiting",
    )
    repository = TaskRepository(InMemoryStore())
    await repository.save(task)
    runs = SimpleNamespace(
        get=AsyncMock(return_value={"status": "interrupted"}),
        create=AsyncMock(),
    )
    state = {"next": ["tools"], "tasks": [{"interrupts": [{"id": "review"}]}]}
    threads = SimpleNamespace(get_state=AsyncMock(return_value=state))
    service = SubagentService(repository, SimpleNamespace(runs=runs, threads=threads))

    restored = await service.refresh(task)
    assert (restored.id, restored.run_id, restored.status) == (task.id, task.run_id, "paused")
    runs.create.assert_not_awaited()

    await service.continue_all(task.parent_thread_id)
    resumed = await repository.read(task.parent_thread_id, task.id)
    assert resumed and (resumed.status, resumed.run_id) == ("waiting", task.run_id)
    assert resumed.server_lifetime == SERVER_LIFETIME
    runs.create.assert_not_awaited()
