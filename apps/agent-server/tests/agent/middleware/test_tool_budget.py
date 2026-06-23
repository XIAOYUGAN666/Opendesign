from langchain.agents.middleware.types import ToolCallRequest

from app.agent.middleware.tool_budget import ToolBudgetMiddleware


def test_tool_budget_rejects_call_after_limit() -> None:
    middleware = ToolBudgetMiddleware(max_tool_calls=0)
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {}},
        runtime=None,
    )

    rejected = middleware.guard(request)

    assert rejected is not None
    assert rejected.status == "error"
