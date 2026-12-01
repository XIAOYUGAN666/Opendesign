from typing import Annotated
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.ui import ui_message_reducer
from langgraph.prebuilt import ToolNode
from langgraph.types import Command

from src.agent.tools.user_input import request_user_input, request_user_input_async


class InputState(MessagesState):
    effective_run_context: dict
    ui: Annotated[list, ui_message_reducer]


def make_graph(selected):
    return (
        StateGraph(InputState)
        .add_node("tools", ToolNode([selected]))
        .add_edge(START, "tools")
        .compile(checkpointer=InMemorySaver())
    )


def initial(selected):
    thread, logical = str(uuid4()), str(uuid4())
    return (
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "input-1",
                            "name": selected.name,
                            "args": {
                                "questions": [{"title": "Which axis?", "options": ["A", "B"]}]
                            },
                        }
                    ],
                )
            ],
            "effective_run_context": {"threadId": thread, "logicalRunId": logical},
        },
        {"configurable": {"thread_id": thread}},
    )


@pytest.mark.asyncio
async def test_waiting_tool_interrupts_then_returns_tool_result_with_same_call_id():
    state, config = initial(request_user_input)
    graph = make_graph(request_user_input)
    await graph.ainvoke(state, config)
    interrupts = (await graph.aget_state(config)).interrupts
    assert len(interrupts) == 1
    interrupt = interrupts[0]
    assert interrupt.value["mode"] == "blocking"
    result = await graph.ainvoke(
        Command(
            resume={
                interrupt.id: {
                    "requestId": interrupt.value["requestId"],
                    "messageId": str(uuid4()),
                    "result": {
                        "kind": "answered",
                        "answers": [
                            {"kind": "option", "questionId": "q1", "optionId": "q1-o2"},
                        ],
                    },
                }
            }
        ),
        config,
    )
    answer = result["messages"][-1]
    assert answer.tool_call_id == "input-1"
    assert answer.artifact["answers"] == [{"question": "Which axis?", "answer": "B"}]


@pytest.mark.asyncio
async def test_async_tool_publishes_and_returns_without_interrupt():
    state, config = initial(request_user_input_async)
    graph = make_graph(request_user_input_async)
    result = await graph.ainvoke(state, config)
    checkpoint = await graph.aget_state(config)
    assert not checkpoint.interrupts
    assert result["ui"][0]["props"]["mode"] == "async"
    assert result["messages"][-1].content.startswith('{"accepted":true')
    assert checkpoint.values["ui"] == result["ui"]
