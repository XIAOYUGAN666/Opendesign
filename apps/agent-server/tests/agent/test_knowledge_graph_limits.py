import pytest
from deepagents.middleware.subagents import create_sub_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)
from langchain.agents.middleware.model_call_limit import (
    ModelCallLimitExceededError,
)
from langchain.agents.middleware.tool_call_limit import (
    ToolCallLimitExceededError,
)
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool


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
