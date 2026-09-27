from __future__ import annotations

import pytest
from deepagents import create_deep_agent
from langchain.agents.middleware import TodoListMiddleware
from langchain.agents.middleware.todo import Todo
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime import create_runtime_tool_selection_middleware


class TodoModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


@pytest.mark.asyncio
async def test_builtin_todos_stream_replace_and_checkpoint_with_runtime_tool_selection() -> None:
    initial: list[Todo] = [
        {"content": "读取模型", "status": "in_progress"},
        {"content": "旧计划", "status": "pending"},
    ]
    revised: list[Todo] = [
        {"content": "读取模型", "status": "completed"},
        {"content": "复核结果", "status": "completed"},
    ]
    model = TodoModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[{
                    "id": "plan-first",
                    "name": "write_todos",
                    "args": {"todos": initial},
                }],
            ),
            AIMessage(
                content="",
                tool_calls=[{
                    "id": "plan-revised",
                    "name": "write_todos",
                    "args": {"todos": revised},
                }],
            ),
            AIMessage(content="复核完成。"),
        ]
    )
    agent = create_deep_agent(
        model=model,
        middleware=[TodoListMiddleware(), create_runtime_tool_selection_middleware()],
        context_schema=AgentRuntimeContext,
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "todo-contract"}}
    values = [
        state
        async for state in agent.astream(
            {"messages": [HumanMessage(content="复核模型")]},
            config,
            context=AgentRuntimeContext(),
            stream_mode="values",
        )
    ]

    assert any(state.get("todos") == initial for state in values)
    assert values[-1]["todos"] == revised
    assert values[-1]["messages"][-1].content == "复核完成。"
    results = [
        message
        for message in values[-1]["messages"]
        if isinstance(message, ToolMessage)
    ]
    assert [message.tool_call_id for message in results] == ["plan-first", "plan-revised"]
    assert all(message.status == "success" for message in results)
    assert (await agent.aget_state(config)).values["todos"] == revised
    assert not (await agent.aget_state({"configurable": {"thread_id": "new-thread"}})).values

    # The frontend reads the official output contract; todos are not message input.
    assert "todos" not in agent.get_input_jsonschema()["properties"]
    todo_schema = agent.get_output_jsonschema()["$defs"]["Todo"]
    assert set(todo_schema["required"]) == {"content", "status"}
    assert todo_schema["properties"]["status"]["enum"] == [
        "pending",
        "in_progress",
        "completed",
    ]
