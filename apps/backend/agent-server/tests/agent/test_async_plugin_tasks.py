from uuid import UUID, uuid4

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.store.memory import InMemoryStore

from app.agent.plugin_runtime.subagents.tasks import (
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
