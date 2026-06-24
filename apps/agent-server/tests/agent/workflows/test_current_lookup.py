from __future__ import annotations

from langchain_core.messages import HumanMessage
import pytest

from app.agent.models import AgentRuntimeContext
from app.agent.workflows.current_lookup import current_lookup_workflow
from app.agent.workflows.current_lookup_query import build_current_lookup_query


class FakeExecutor:
    def __init__(self, result: object | None = None, error: Exception | None = None) -> None:
        self.result = result if result is not None else {"answer": "南京当前天气晴"}
        self.error = error
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def execute(self, tool_name: str, arguments: dict[str, object]) -> object:
        self.calls.append((tool_name, arguments))
        if self.error is not None:
            raise self.error
        return self.result


def test_current_lookup_query_uses_runtime_date_without_model_cutoff() -> None:
    query = build_current_lookup_query(
        "南京天气",
        AgentRuntimeContext(currentDate="2026-06-24", timezone="Asia/Shanghai"),
    )

    assert "南京天气" in query
    assert "2026-06-24" in query
    assert "2024-06" not in query


@pytest.mark.asyncio
async def test_current_lookup_calls_one_visible_web_tool() -> None:
    executor = FakeExecutor()

    result = await current_lookup_workflow(
        {
            "messages": [HumanMessage(content="现在南京是什么天气")],
            "runtimeContext": AgentRuntimeContext(currentDate="2026-06-24"),
            "visibleToolNames": ["web_search"],
            "executor": executor,
        }
    )

    assert len(executor.calls) == 1
    assert executor.calls[0][0] == "web_search"
    query = executor.calls[0][1]["query"]
    assert "南京" in str(query)
    assert "当前" in str(query) or "2026-06-24" in str(query)
    assert "2024-06" not in str(query)
    assert result["toolCallCounts"] == {"web_search": 1}
    assert result["queryRewriteCount"] == 0
    assert result["errorClass"] is None


@pytest.mark.asyncio
async def test_current_lookup_network_error_stops_with_error_class() -> None:
    executor = FakeExecutor(error=OSError("SSL EOF occurred"))

    result = await current_lookup_workflow(
        {
            "messages": [HumanMessage(content="现在南京是什么天气")],
            "runtimeContext": AgentRuntimeContext(currentDate="2026-06-24"),
            "visibleToolNames": ["web_search"],
            "executor": executor,
        }
    )

    assert len(executor.calls) == 1
    assert result["errorClass"] == "network_error"
    assert result["toolCallCounts"] == {"web_search": 1}


@pytest.mark.asyncio
async def test_current_lookup_requires_visible_web_tool() -> None:
    executor = FakeExecutor()

    result = await current_lookup_workflow(
        {
            "messages": [HumanMessage(content="现在南京是什么天气")],
            "runtimeContext": AgentRuntimeContext(currentDate="2026-06-24"),
            "visibleToolNames": [],
            "executor": executor,
        }
    )

    assert executor.calls == []
    assert result["errorClass"] == "capability_unavailable"
