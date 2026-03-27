from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.graphs.nodes import compose_response, execute_tool_calls, plan_tool_calls
from app.graphs.state import AppGraphState


def _force_qa_intent(_state: AppGraphState) -> dict[str, str]:
    return {"intent": "qa", "status": "classified"}


def build_qa_graph():
    builder = StateGraph(AppGraphState)
    builder.add_node("force_qa_intent", _force_qa_intent)
    builder.add_node("plan_tool_calls", plan_tool_calls)
    builder.add_node("execute_tool_calls", execute_tool_calls)
    builder.add_node("compose_response", compose_response)

    builder.add_edge(START, "force_qa_intent")
    builder.add_edge("force_qa_intent", "plan_tool_calls")
    builder.add_edge("plan_tool_calls", "execute_tool_calls")
    builder.add_edge("execute_tool_calls", "compose_response")
    builder.add_edge("compose_response", END)
    return builder
