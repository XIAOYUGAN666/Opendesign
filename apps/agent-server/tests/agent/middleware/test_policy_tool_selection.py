from types import SimpleNamespace

import pytest
from langchain.agents.middleware import ModelRequest

from app.agent.middleware.policy_tool_selection import PolicyToolSelectionMiddleware


def test_policy_tool_selection_filters_by_visible_names() -> None:
    middleware = PolicyToolSelectionMiddleware(lambda state: {"allowed_tool"})
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[SimpleNamespace(name="allowed_tool"), SimpleNamespace(name="blocked_tool")],
        state={},
    )
    captured = {}

    def handler(next_request: ModelRequest):
        captured["tools"] = next_request.tools
        return "ok"

    assert middleware.wrap_model_call(request, handler) == "ok"
    assert [tool.name for tool in captured["tools"]] == ["allowed_tool"]


@pytest.mark.asyncio
async def test_policy_tool_selection_filters_async_model_call() -> None:
    middleware = PolicyToolSelectionMiddleware(lambda state: {"allowed_tool"})
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[SimpleNamespace(name="allowed_tool"), SimpleNamespace(name="blocked_tool")],
        state={},
    )
    captured = {}

    async def handler(next_request: ModelRequest):
        captured["tools"] = next_request.tools
        return "ok"

    assert await middleware.awrap_model_call(request, handler) == "ok"
    assert [tool.name for tool in captured["tools"]] == ["allowed_tool"]
