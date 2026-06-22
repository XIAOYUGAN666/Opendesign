from __future__ import annotations

from typing import Annotated, Any

from langchain_core.tools import InjectedToolCallId, tool
from langgraph.types import interrupt


@tool("frontend_get_selection")
def frontend_get_selection(
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Any:
    """Read the user's current frontend selection through the OpenDesign client."""
    return interrupt(
        {
            "type": "tool",
            "tool_call": {
                "id": tool_call_id,
                "name": "frontend_get_selection",
                "args": {},
            },
        }
    )


FRONTEND_TOOLS = {
    "frontend_get_selection": frontend_get_selection,
}


def create_frontend_tools(enabled_names: set[str]) -> list[Any]:
    return [
        tool_definition
        for name, tool_definition in FRONTEND_TOOLS.items()
        if name in enabled_names
    ]
