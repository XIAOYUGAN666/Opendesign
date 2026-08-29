import pytest
from deepagents.middleware.subagents import create_sub_agent
from httpx import ConnectError
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)
from langchain.agents.structured_output import ToolStrategy
from langchain.agents.middleware.model_call_limit import (
    ModelCallLimitExceededError,
)
from langchain.agents.middleware.tool_call_limit import (
    ToolCallLimitExceededError,
)
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from neo4j.exceptions import ServiceUnavailable

import app.agent.params.subagents.knowledge_graph.middleware as module

class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


def test_model_limit_error_raises_before_the_next_model_call() -> None:
    middleware = ModelCallLimitMiddleware(run_limit=4, exit_behavior="error")

    with pytest.raises(ModelCallLimitExceededError):
        middleware.before_model(
            {"messages": [], "run_model_call_count": 4},
            runtime=None,
        )


async def test_compiled_subagent_stops_at_named_tool_limit() -> None:
    executions: list[str] = []

    @tool
    def search_graph_evidence(query: str) -> str:
        """Return deterministic graph evidence for the limit characterization."""
        executions.append(query)
        return f"evidence:{query}"

    model = ToolCallingFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "first-search",
                        "name": "search_graph_evidence",
                        "args": {"query": "first"},
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "second-search",
                        "name": "search_graph_evidence",
                        "args": {"query": "second"},
                    }
                ],
            ),
            AIMessage(content="This response must never be requested."),
        ]
    )
    subagent = create_sub_agent(
        {
            "name": "limit-characterization",
            "description": "Characterize the official hard tool limit.",
            "system_prompt": "Use the search tool when needed.",
            "tools": [search_graph_evidence],
            "model": model,
            "middleware": [
                ToolCallLimitMiddleware(
                    tool_name="search_graph_evidence",
                    run_limit=1,
                    exit_behavior="error",
                )
            ],
        }
    )

    with pytest.raises(ToolCallLimitExceededError):
        await subagent.ainvoke({"messages": [HumanMessage(content="go")]})

    assert executions == ["first"]
    assert model.i == 2


def test_deadline_guard_returns_structured_timeout_before_a_model_call() -> None:
    guard = module._KnowledgeGraphDeadlineMiddleware(
        deadline_seconds=180,
        clock=lambda: 200.0,
    )

    update = guard.before_model(
        {"knowledge_graph_started_at": 0.0, "knowledge_graph_deadline_at": 180.0},
        runtime=None,
    )

    assert update is not None
    assert update["jump_to"] == "end"
    result = update["structured_response"]
    assert isinstance(result, module.ResearchResult)
    assert result.status == "timeout"
    assert result.termination_reason == "deadline_exceeded"
    assert result.elapsed_ms == 200000


def test_deadline_guard_does_not_dispatch_an_expired_tool_call() -> None:
    guard = module._KnowledgeGraphDeadlineMiddleware(
        deadline_seconds=180,
        clock=lambda: 200.0,
    )
    request = type(
        "Request",
        (),
        {
            "state": {"knowledge_graph_deadline_at": 180.0},
            "tool_call": {"id": "expired-tool", "name": "search_graph_evidence"},
        },
    )()
    dispatched: list[object] = []

    response = guard.wrap_tool_call(
        request,
        lambda received: dispatched.append(received),
    )

    assert dispatched == []
    assert response.name == "search_graph_evidence"
    assert response.tool_call_id == "expired-tool"
    assert "timeout" in str(response.content)


async def test_compiled_subagent_deadline_returns_structured_timeout_without_a_model_call() -> None:
    model = ToolCallingFakeModel(responses=[AIMessage(content="must not run")])
    subagent = create_sub_agent(
        {
            "name": "deadline-characterization",
            "description": "Characterize the official deadline jump.",
            "system_prompt": "Do not run after the deadline.",
            "tools": [],
            "model": model,
            "middleware": [
                module._KnowledgeGraphDeadlineMiddleware(deadline_seconds=0),
            ],
            "response_format": ToolStrategy(module.ResearchResult),
        }
    )

    result = await subagent.ainvoke({"messages": [HumanMessage(content="go")]})

    assert model.i == 0
    assert result["structured_response"].status == "timeout"
    assert result["structured_response"].termination_reason == "deadline_exceeded"


def test_retry_classifier_only_accepts_explicit_transient_errors() -> None:
    assert module._is_transient_tool_error(ConnectError("connection lost")) is True
    assert module._is_transient_tool_error(ServiceUnavailable("cluster unavailable")) is True
    assert module._is_transient_tool_error(TimeoutError("transport timeout")) is False
