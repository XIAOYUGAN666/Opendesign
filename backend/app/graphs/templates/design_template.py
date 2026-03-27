from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.graphs.nodes import classify_intent, compose_response, execute_tool_calls, plan_tool_calls
from app.graphs.state import AppGraphState


def build_design_graph():
    builder = StateGraph(AppGraphState)
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("plan_tool_calls", plan_tool_calls)
    builder.add_node("execute_tool_calls", execute_tool_calls)
    builder.add_node("compose_response", compose_response)

    builder.add_edge(START, "classify_intent")
    builder.add_edge("classify_intent", "plan_tool_calls")
    builder.add_edge("plan_tool_calls", "execute_tool_calls")
    builder.add_edge("execute_tool_calls", "compose_response")
    builder.add_edge("compose_response", END)
    return builder
