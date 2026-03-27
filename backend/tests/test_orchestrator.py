import asyncio

from app.runtime.orchestrator import ExecutionRequest, ORCHESTRATOR


async def _collect_events(request: ExecutionRequest):
    items = []
    async for event in ORCHESTRATOR.stream(request):
        items.append(event)
    return items


def test_orchestrator_stream_returns_updates_and_final():
    request = ExecutionRequest(
        session_id="s1",
        user_input="请做木梁初步校核",
        graph_id="design",
        model="mock:assistant",
        tool_calls=[],
        trace_id="trace-1",
        run_id="run-1",
    )

    events = asyncio.run(_collect_events(request))

    assert len(events) >= 2
    assert any(evt["type"] == "updates" for evt in events)
    assert events[-1]["type"] == "final"
    assert "final_response" in events[-1]["payload"]


def test_orchestrator_can_abort():
    request = ExecutionRequest(
        session_id="s2",
        user_input="执行并中断",
        graph_id="design",
        model="mock:assistant",
        tool_calls=[],
        trace_id="trace-2",
        run_id="run-2",
    )

    called = {"value": False}

    def should_abort() -> bool:
        if not called["value"]:
            called["value"] = True
            return True
        return True

    async def _run():
        out = []
        async for event in ORCHESTRATOR.stream(request, should_abort=should_abort):
            out.append(event)
        return out

    events = asyncio.run(_run())
    assert events
    assert events[0]["type"] == "aborted"
