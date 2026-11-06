from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from langchain_core.tools import tool
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.run_context import EffectiveRunContext
from app.agent.params.middleware.runtime import (
    create_runtime_tool_selection_middleware,
    select_runtime_tools,
)


@tool
def web_search(query: str) -> str:
    """Search test web."""
    return query


@tool
def web_fetch(url: str) -> str:
    """Fetch test web."""
    return url


@tool
def read_status() -> str:
    """Read test MCP status."""
    return "ok"


@tool
def write_todos() -> str:
    """Represent a Deep Agents built-in tool name in tests."""
    return "ok"


def names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def effective(enabled: bool) -> EffectiveRunContext:
    return EffectiveRunContext(
        thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="full_access",
        permission_profile_revision=1, reviewer_route="none", web_access_enabled=enabled,
    )


def test_select_runtime_tools_hides_both_web_tools_without_frozen_authority() -> None:
    tools = [web_search, web_fetch, read_status, write_todos]
    for context in (None, AgentRuntimeContext(), {"web_access_enabled": True}):
        assert names(select_runtime_tools(tools, context)) == ["read_status", "write_todos"]


def test_select_runtime_tools_uses_only_frozen_intent_even_in_full_access() -> None:
    tools = [web_search, web_fetch, read_status]
    assert names(select_runtime_tools(tools, effective(False))) == ["read_status"]
    assert names(select_runtime_tools(tools, effective(True))) == ["web_search", "web_fetch", "read_status"]


@pytest.mark.asyncio
async def test_runtime_tool_selection_middleware_calls_handler_with_filtered_tools() -> None:
    @dataclass
    class FakeRequest:
        runtime: Runtime
        tools: list[Any]

        def override(self, **kwargs: Any) -> "FakeRequest":
            return FakeRequest(
                runtime=kwargs.get("runtime", self.runtime),
                tools=kwargs.get("tools", self.tools),
            )

    middleware = create_runtime_tool_selection_middleware(effective(False))
    request = FakeRequest(
        runtime=Runtime(context={"web_access_enabled": True}),
        tools=[web_search, web_fetch, read_status],
    )

    async def handler(updated_request: FakeRequest) -> list[str]:
        return names(updated_request.tools)

    assert "wrap_model_call" not in type(middleware).__dict__
    assert "awrap_model_call" in type(middleware).__dict__

    assert await middleware.awrap_model_call(request, handler) == ["read_status"]


@pytest.mark.asyncio
async def test_middleware_factory_passes_frozen_intent_instead_of_runtime_toggle() -> None:
    import logging
    from types import SimpleNamespace
    from app.agent.params.middleware.factory import create_middleware_param
    from app.agent.params.model import ModelEnvironment

    middleware = create_middleware_param(
        model_environment=ModelEnvironment("fixture", "fixture"),
        logger=logging.getLogger("test"), effective_run_context=effective(True),
    )[2]
    request = SimpleNamespace(
        tools=[web_search, web_fetch, read_status],
        runtime=Runtime(context={"web_access_enabled": False}),
        override=lambda **kwargs: SimpleNamespace(**kwargs),
    )
    async def handler(updated):
        return names(updated.tools)
    assert await middleware.awrap_model_call(request, handler) == ["web_search", "web_fetch", "read_status"]
