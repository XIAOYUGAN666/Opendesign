"""Offline contracts for the pinned Deep Agents and LangChain child stack."""

import inspect

import deepagents
import pytest
from deepagents import create_deep_agent
from deepagents.middleware.subagents import SubAgent
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import ToolRuntime, tool
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from pydantic import BaseModel


class ResearchResult(BaseModel):
    answer: str


def test_pinned_child_construction_contract() -> None:
    assert deepagents.__version__ == "0.7.18"
    assert {"name", "description", "system_prompt", "model", "tools", "middleware",
            "response_format", "interrupt_on"} <= SubAgent.__annotations__.keys()
    assert "response_format" in inspect.signature(create_agent).parameters
    assert "subgraphs" in inspect.signature(
        create_deep_agent(model=FakeListChatModel(responses=["done"]), tools=[]).astream
    ).parameters
    assert ToolStrategy(ResearchResult).schema is ResearchResult
    assert hasattr(ModelRequest, "override")


@pytest.mark.asyncio
async def test_content_and_artifact_keeps_model_visible_content_separate() -> None:
    @tool(response_format="content_and_artifact")
    def evidence(query: str) -> tuple[str, dict[str, str]]:
        """Return synthetic safe evidence with an invocation-local artifact."""
        return f"Evidence for {query}", {"private": "synthetic"}

    from langchain_core.messages import ToolMessage

    result = await evidence.ainvoke(
        {"name": "evidence", "args": {"query": "bridge"}, "id": "synthetic-call", "type": "tool_call"}
    )
    assert isinstance(result, ToolMessage)
    assert result.content == "Evidence for bridge"
    assert result.artifact == {"private": "synthetic"}


def test_tool_runtime_is_not_model_visible_when_used_by_agent() -> None:
    @tool
    def scoped_search(query: str, runtime: ToolRuntime) -> str:
        """Read synthetic scoped evidence."""
        return query

    child = create_agent(
        model=FakeListChatModel(responses=["done"]), tools=[scoped_search]
    )
    assert "tools" in child.nodes
    assert "runtime" not in scoped_search.tool_call_schema.model_fields
