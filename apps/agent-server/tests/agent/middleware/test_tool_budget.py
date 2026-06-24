from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage
import pytest

from app.agent.middleware.tool_budget import ToolBudgetMiddleware
from app.agent.policy.models import ToolBudget


def test_tool_budget_rejects_call_after_limit() -> None:
    middleware = ToolBudgetMiddleware(ToolBudget(maxToolCalls=0))
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {}},
        runtime=None,
    )

    rejected = middleware.guard(request)

    assert rejected is not None
    assert rejected.status == "error"


def test_tool_budget_counts_successful_calls() -> None:
    middleware = ToolBudgetMiddleware(ToolBudget(maxToolCalls=2))
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {}},
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda next_request: ToolMessage(
            content="ok",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        ),
    )

    assert result.status == "success"
    assert request.state["toolCallCounts"] == {"web_search": 1}


def test_tool_budget_counts_failed_calls() -> None:
    middleware = ToolBudgetMiddleware(ToolBudget(maxToolCalls=2))
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {}},
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda next_request: ToolMessage(
            content="failed",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="error",
        ),
    )

    assert result.status == "error"
    assert request.state["toolCallCounts"] == {"web_search": 1}


def test_tool_budget_rejects_per_tool_limit() -> None:
    middleware = ToolBudgetMiddleware(
        ToolBudget(maxToolCalls=5, maxCallsPerTool={"web_search": 1})
    )
    request = ToolCallRequest(
        tool_call={"id": "call_2", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {"web_search": 1}},
        runtime=None,
    )

    rejected = middleware.guard(request)

    assert rejected is not None
    assert rejected.status == "error"


@pytest.mark.asyncio
async def test_tool_budget_counts_async_successful_calls() -> None:
    middleware = ToolBudgetMiddleware(ToolBudget(maxToolCalls=2))
    request = ToolCallRequest(
        tool_call={"id": "call_3", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {}},
        runtime=None,
    )

    async def handler(next_request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content="ok",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        )

    result = await middleware.awrap_tool_call(request, handler)

    assert result.status == "success"
    assert request.state["toolCallCounts"] == {"web_search": 1}
