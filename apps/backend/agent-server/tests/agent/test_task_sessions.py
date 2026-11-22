import asyncio
from types import SimpleNamespace

import pytest
from deepagents import create_deep_agent
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.store.memory import InMemoryStore

from app.agent.params.middleware.run_activity import RunActivityMiddleware
from tests.agent.test_run_activity import Model, authority, config


@pytest.mark.asyncio
async def test_parallel_native_calls_persist_separate_transcripts_and_times():
    ctx = authority()
    store = InMemoryStore()
    calls = [
        {
            "name": "task",
            "id": f"call-{i}",
            "args": {"description": f"PROMPT-{i}", "subagent_type": "worker"},
        }
        for i in range(3)
    ]
    child = create_agent(
        model=Model(responses=[AIMessage(content="done")]),
        middleware=[RunActivityMiddleware(effective_run_context=ctx, scope="task")],
    )
    graph = create_deep_agent(
        model=Model(
            responses=[
                AIMessage(content="", tool_calls=calls),
                AIMessage(content="parent done"),
            ]
        ),
        subagents=[{"name": "worker", "description": "worker", "runnable": child}],
        middleware=[RunActivityMiddleware(effective_run_context=ctx)],
        store=store,
    )
    await graph.ainvoke({"messages": [HumanMessage(content="PARENT")]}, config(ctx))
    namespace = ("task-sessions", str(ctx.thread_id))
    for i in range(3):
        item = await store.aget(namespace, f"transcript:{ctx.logical_run_id}:call-{i}")
        assert item.value["messages"][0]["content"] == f"PROMPT-{i}"
        assert all(
            f"PROMPT-{other}" not in str(item.value) for other in range(3) if other != i
        )
        summary = (
            await store.aget(namespace, f"summary:{ctx.logical_run_id}:call-{i}")
        ).value
        assert summary["terminal"] == "complete"
        assert summary["startedAt"] <= summary["terminalAt"]


@pytest.mark.asyncio
async def test_projection_outage_cannot_change_tool_result_or_original_error():
    ctx = authority()

    class Unavailable:
        async def aget(self, *args, **kwargs):
            raise RuntimeError("storage unavailable")

        async def aput(self, *args, **kwargs):
            raise RuntimeError("storage unavailable")

    request = SimpleNamespace(
        tool_call={"name": "task", "id": "call"},
        runtime=SimpleNamespace(store=Unavailable()),
        state={
            "messages": [
                AIMessage(
                    content="",
                    id="owner",
                    tool_calls=[{"name": "task", "id": "call", "args": {}}],
                )
            ]
        },
    )
    middleware = RunActivityMiddleware(effective_run_context=ctx)

    async def success(request):
        return "original result"

    assert await middleware.awrap_tool_call(request, success) == "original result"

    async def cancel(request):
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await middleware.awrap_tool_call(request, cancel)


@pytest.mark.asyncio
async def test_resumed_task_keeps_start_and_updates_transport_identity():
    from datetime import datetime, timezone
    from uuid import uuid4
    from app.agent.params.middleware.task_sessions import (
        TaskSessionSummary,
        TaskSessionWriter,
    )

    ctx = authority()
    store = InMemoryStore()
    first = TaskSessionSummary(
        thread_id=ctx.thread_id,
        logical_run_id=ctx.logical_run_id,
        transport_run_id=uuid4(),
        tool_call_id="resumed",
        owner_message_id="owner",
        started_at=datetime.now(timezone.utc),
    )
    writer = TaskSessionWriter(store, first)
    await writer.start()
    await writer.capture([HumanMessage(content="original task", id="prompt")])
    next_transport = uuid4()
    resumed = TaskSessionWriter(
        store, first.model_copy(update={"transport_run_id": next_transport})
    )
    await resumed.start()
    assert resumed.summary.started_at == first.started_at
    assert resumed.summary.transport_run_id == next_transport
    assert [message.text for message in resumed.messages] == ["original task"]
    await resumed.finish("complete")
    stale = TaskSessionWriter(store, first)
    await stale.start()
    await stale.capture([HumanMessage(content="late duplicate", id="duplicate")])
    await stale.finish("error")
    assert stale.summary.terminal == "complete"
    assert stale.summary.transport_run_id == next_transport
    saved = await store.aget(writer.namespace, f"transcript:{ctx.logical_run_id}:resumed")
    assert "late duplicate" not in str(saved.value)
