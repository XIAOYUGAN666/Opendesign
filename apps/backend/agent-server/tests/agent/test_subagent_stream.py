from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from app.agent.params.subagents import create_subagents_param
from app.agent.params.model.environment import ModelEnvironment


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


@tool
def lookup(query: str) -> str:
    """Return deterministic evidence for the stream contract test."""
    return f"evidence:{query}"


async def test_dictionary_subagent_emits_root_task_and_namespaced_messages(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    children = create_subagents_param(
        model_environment=ModelEnvironment(
            openai_api_key="openai-test", deepseek_api_key="deepseek-test"
        )
    )
    assert [item["name"] for item in children] == ["general-purpose", "knowledge-researcher"]
    from langgraph.graph.state import CompiledStateGraph
    assert isinstance(children[1]["runnable"], CompiledStateGraph)

    main_model = ToolCallingFakeModel(responses=[
        AIMessage(content="", tool_calls=[{"id": "call-task", "name": "task", "args": {"description": "Research timber constraints", "subagent_type": "researcher"}}]),
        AIMessage(content="parent done"),
    ])
    subagent_model = ToolCallingFakeModel(responses=[
        AIMessage(content="", tool_calls=[{"id": "call-lookup", "name": "lookup", "args": {"query": "timber"}}]),
        AIMessage(content="subagent summary"),
    ])
    agent = create_deep_agent(
        model=main_model,
        subagents=[{"name": "researcher", "description": "Research deterministic test evidence.", "system_prompt": "Use lookup, then summarize.", "tools": [lookup], "model": subagent_model}],
    )

    events = [event async for event in agent.astream({"messages": [HumanMessage(content="go")]}, stream_mode=["messages", "updates"], subgraphs=True)]
    root_messages = [payload[0] for namespace, mode, payload in events if namespace == () and mode == "messages"]
    scoped_messages = [payload[0] for namespace, mode, payload in events if namespace and namespace[0].startswith("tools:") and mode == "messages"]

    assert any(isinstance(message, AIMessage) and any(call["name"] == "task" for call in message.tool_calls) for message in root_messages)
    assert any(isinstance(message, ToolMessage) and message.name == "task" and message.tool_call_id == "call-task" for message in root_messages)
    assert any(isinstance(message, AIMessage) and any(call["name"] == "lookup" for call in message.tool_calls) for message in scoped_messages)
    assert any(isinstance(message, ToolMessage) and message.name == "lookup" and message.content == "evidence:timber" for message in scoped_messages)
    assert any(isinstance(message, AIMessage) and message.content == "subagent summary" for message in scoped_messages)
