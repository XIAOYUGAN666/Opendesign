import json
import os

import pytest
from deepagents import CompiledSubAgent, create_deep_agent
from langchain.agents import create_agent
from langchain.agents.structured_output import ProviderStrategy, ToolStrategy
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from pydantic import BaseModel


class ToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


class Evidence(BaseModel):
    fact: str


@tool
def lookup(query: str) -> str:
    """Find a synthetic source."""
    return f"private source: {query}"


async def test_compiled_task_returns_only_structured_evidence():
    child = create_agent(
        ToolModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {"id": "lookup", "name": "lookup", "args": {"query": "timber"}}
                    ],
                ),
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "evidence",
                            "name": "Evidence",
                            "args": {"fact": "verified"},
                        }
                    ],
                ),
            ]
        ),
        tools=[lookup],
        response_format=ToolStrategy(Evidence),
    )
    parent = create_deep_agent(
        model=ToolModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "task-1",
                            "name": "task",
                            "args": {
                                "description": "Find a source",
                                "subagent_type": "researcher",
                            },
                        }
                    ],
                ),
                AIMessage(content="done"),
            ]
        ),
        subagents=[
            CompiledSubAgent(
                name="researcher",
                description="Find evidence",
                runnable=child,
                mode="isolated",
            )
        ],
    )
    messages = [
        (namespace, payload[0])
        async for namespace, payload in parent.astream(
            {"messages": [HumanMessage(content="Find a timber source")]},
            stream_mode="messages",
            subgraphs=True,
        )
    ]
    assert any(
        not namespace
        and isinstance(message, AIMessage)
        and any(call["id"] == "task-1" for call in message.tool_calls)
        for namespace, message in messages
    )
    assert any(
        namespace
        and isinstance(message, ToolMessage)
        and message.content == "private source: timber"
        for namespace, message in messages
    )
    results = [
        message
        for namespace, message in messages
        if not namespace and isinstance(message, ToolMessage)
    ]
    assert len(results) == 1
    assert results[0].tool_call_id == "task-1"
    assert json.loads(results[0].content) == {"fact": "verified"}


@pytest.mark.live_luna
@pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS") != "1",
    reason="explicit opt-in for a billable synthetic tool and schema probe",
)
async def test_live_luna_uses_tool_and_native_structured_output():
    from app.agent.params.model.environment import load_model_environment
    from app.agent.params.subagents.knowledge_researcher.definition import (
        create_luna_research_model,
    )

    agent = create_agent(
        create_luna_research_model(load_model_environment()),
        tools=[lookup],
        response_format=ProviderStrategy(Evidence),
    )
    state = await agent.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content="First call lookup with query 'timber'. Then set fact to the exact tool result."
                )
            ]
        }
    )
    assert any(
        isinstance(message, ToolMessage) and message.name == "lookup"
        for message in state["messages"]
    )
    assert state["structured_response"] == Evidence(fact="private source: timber")
