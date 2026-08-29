from deepagents import create_deep_agent
from deepagents.middleware.subagents import create_sub_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from app.agent.params.subagents import create_subagents_param
import app.agent.params.subagents.knowledge_graph as knowledge_graph_module
import app.agent.params.subagents.knowledge_graph.definition as knowledge_graph_definition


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
    assert [item["name"] for item in create_subagents_param()] == [
        "knowledge-graph-researcher",
    ]
    knowledge_spec = create_subagents_param()[0]
    assert "middleware" in knowledge_spec
    assert knowledge_spec["response_format"].schema is knowledge_graph_module.ResearchResult
    assert "state_schema" not in knowledge_spec
    assert "interrupt_on" not in knowledge_spec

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


async def test_knowledge_graph_researcher_compiles_tool_strategy_response(monkeypatch) -> None:
    model = ToolCallingFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "research-result",
                        "name": "ResearchResult",
                        "args": {
                            "status": "success",
                            "answer": "Grounded evidence summary.",
                            "termination_reason": "completed",
                        },
                    }
                ],
            )
        ]
    )
    monkeypatch.setattr(knowledge_graph_definition, "_create_model", lambda: model)
    monkeypatch.setattr(knowledge_graph_definition, "_create_tools", lambda: [])

    subagent = create_sub_agent(
        knowledge_graph_definition.create_knowledge_graph_researcher()
    )

    result = await subagent.ainvoke({"messages": [HumanMessage(content="go")]})

    structured_response = result["structured_response"]
    assert isinstance(structured_response, knowledge_graph_module.ResearchResult)
    assert structured_response.status == "success"
    assert structured_response.answer == "Grounded evidence summary."
