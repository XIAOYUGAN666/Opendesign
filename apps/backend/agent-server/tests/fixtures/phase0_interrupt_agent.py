from __future__ import annotations

import operator
from typing import Annotated, Literal

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt


class InterruptState(MessagesState):
    mode: Literal["single", "parallel"]
    received_responses: Annotated[list[dict[str, object]], operator.add]


def approval_node(slot: str):
    def request_approval(_: InterruptState) -> dict[str, object]:
        response = interrupt(
            {
                "kind": "approval_required",
                "schema_version": 1,
                "actions": [{
                    "tool_call_id": slot,
                    "action_hash": "a" * 64,
                    "display": {"title": "审批", "summary": "兼容性测试"},
                    "reason": "需要决定",
                    "allowed_options": ["deny", "once", "thread"],
                    "grant_descriptor": {"descriptor_hash": "b" * 64, "display": f"fixture {slot}"},
                }],
            }
        )
        return {
            "messages": [AIMessage(content=f"received {slot}")],
            "received_responses": [{"slot": slot, "response": response}],
        }

    return request_approval


def route(state: InterruptState) -> str | list[str]:
    return "single" if state["mode"] == "single" else ["parallel_a", "parallel_b"]


builder = StateGraph(InterruptState)
builder.add_node("single", approval_node("single"))
builder.add_node("parallel_a", approval_node("parallel_a"))
builder.add_node("parallel_b", approval_node("parallel_b"))
builder.add_conditional_edges(START, route)
builder.add_edge("single", END)
builder.add_edge("parallel_a", END)
builder.add_edge("parallel_b", END)
graph = builder.compile()
