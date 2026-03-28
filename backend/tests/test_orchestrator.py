import asyncio

from app.runtime.orchestrator import AgentExecutionRequest, ORCHESTRATOR


async def _collect_events_new(request: AgentExecutionRequest):
    items = []
    async for event in ORCHESTRATOR.stream(request):
        items.append(event)
    return items


def test_orchestrator_stream_returns_updates_and_final():
    request = AgentExecutionRequest(
        task_id="task-test-1",
        tenant_id="tenant-a",
        client_id="client-a",
        input_prompt="请做木梁初步校核",
        model="openai:gpt-4.1-mini",
        trace_id="trace-1",
        run_id="run-1",
    )

    events = asyncio.run(_collect_events_new(request))

    assert len(events) >= 1
    assert any(evt["type"] == "progress" for evt in events)
    assert events[-1]["type"] in {"result", "error"}
