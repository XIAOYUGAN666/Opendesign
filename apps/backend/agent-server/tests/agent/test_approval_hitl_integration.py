from __future__ import annotations

from dataclasses import dataclass

import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.approval.types import ReviewDecision, ToolIdentity
from app.agent.params.middleware.runtime_mcp import RuntimeMCPRegistry, RuntimeMCPToolEntry


CONNECTOR_ID = "ci_0123456789abcdef0123456789abcdef"


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


external_calls: list[str] = []


@tool(f"{CONNECTOR_ID}_allow_tool")
def allow_tool(value: int) -> str:
    """Allow tool."""
    external_calls.append("allow")
    return str(value)


@tool(f"{CONNECTOR_ID}_human_tool")
def human_tool(value: int) -> str:
    """Human tool."""
    external_calls.append("human")
    return str(value)


@tool(f"{CONNECTOR_ID}_deny_tool")
def deny_tool(value: int) -> str:
    """Deny tool."""
    external_calls.append("deny")
    return str(value)


def make_registry() -> RuntimeMCPRegistry:
    tools = [allow_tool, human_tool, deny_tool]
    return RuntimeMCPRegistry(
        tools_by_adapter_name={
            item.name: RuntimeMCPToolEntry(
                identity=ToolIdentity(CONNECTOR_ID, item.name.removeprefix(f"{CONNECTOR_ID}_")),
                adapter_tool_name=item.name,
                native_tool_name=item.name.removeprefix(f"{CONNECTOR_ID}_"),
                connector_instance_id=CONNECTOR_ID,
                transport="http",
                url="http://127.0.0.1:8765/mcp",
                tool=item,
                metadata={"annotations": {"title": item.description.split(".")[0]}},
                risk="write",
            )
            for item in tools
        }
    )


@dataclass
class RegistryService:
    registry: RuntimeMCPRegistry

    async def get_registry_for_runtime(self, runtime):
        return self.registry

    async def refresh_registry_for_runtime(self, runtime):
        return self.registry


class Reviewer:
    async def ainvoke(self, messages):
        content = str(messages[-1].content)
        if "allow_tool" in content:
            parsed = ReviewDecision(decision="allow", risk_codes=["NONE"], reason="allow")
        elif "human_tool" in content:
            parsed = ReviewDecision(
                decision="ask", risk_codes=["AMBIGUOUS_ACTION"], reason="human"
            )
        else:
            parsed = ReviewDecision(
                decision="deny", risk_codes=["PROMPT_INJECTION"], reason="deny"
            )
        return {"parsed": parsed, "raw": object()}


@pytest.mark.asyncio
async def test_mixed_batch_uses_one_official_interrupt_and_final_gate() -> None:
    external_calls.clear()
    model = ToolCallingFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {"id": "call-allow", "name": allow_tool.name, "args": {"value": 1}},
                    {"id": "call-human", "name": human_tool.name, "args": {"value": 2}},
                    {"id": "call-deny", "name": deny_tool.name, "args": {"value": 3}},
                ],
            ),
            AIMessage(content="done"),
        ]
    )
    approval = ApprovalPolicyMiddleware(
        registry_service=RegistryService(make_registry()), reviewer=Reviewer()
    )
    graph = create_agent(
        model=model,
        tools=[allow_tool, human_tool, deny_tool],
        middleware=[approval],
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "thread-mixed"}}

    first = await graph.ainvoke({"messages": [HumanMessage(content="go")]}, config=config)

    interrupt = first["__interrupt__"][0].value
    assert interrupt["action_requests"] == [
        {"name": human_tool.name, "args": {"value": 2}, "description": "Human tool"}
    ]
    assert external_calls == []

    resumed = await graph.ainvoke(
        Command(
            resume={"decisions": [{"type": "approve"}]},
            update={
                "task_approval_grants": [
                    {
                        "connector_instance_id": CONNECTOR_ID,
                        "tool_name": "human_tool",
                    }
                ]
            },
        ),
        config=config,
    )

    assert external_calls == ["allow", "human"]
    assert resumed["task_approval_grants"] == [
        {"connector_instance_id": CONNECTOR_ID, "tool_name": "human_tool"}
    ]
    denied = [
        message
        for message in resumed["messages"]
        if isinstance(message, ToolMessage) and message.tool_call_id == "call-deny"
    ]
    assert denied and denied[-1].status == "error"
