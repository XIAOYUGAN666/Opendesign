from __future__ import annotations

from langgraph.graph import END

from app.agent.state import AgentState


def route_after_model(state: AgentState) -> str:
    messages = state.get("messages", [])
    if not messages:
        return END
    tool_calls = getattr(messages[-1], "tool_calls", None)
    return "tools" if tool_calls else END
