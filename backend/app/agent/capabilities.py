from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool

from app.agent.tool_policy import is_rfem_tool


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", "") or "")


def is_dlubal_knowledge_tool(tool: Any) -> bool:
    return _tool_name(tool) == "search_dlubal_knowledge"


def select_tools_for_state(
    *,
    state: dict[str, Any],
    tools: Sequence[BaseTool],
    web_tools: Sequence[BaseTool],
) -> list[BaseTool]:
    selected: list[BaseTool] = []
    web_ids = {id(tool) for tool in web_tools}
    web_enabled = bool(state.get("web_search_enabled", False))
    dlubal_enabled = bool(state.get("dlubal_knowledge_enabled", False))
    rfem_enabled = bool(state.get("rfem_mcp_enabled", False))

    for tool in tools:
        if web_enabled and id(tool) in web_ids:
            selected.append(tool)
        elif dlubal_enabled and is_dlubal_knowledge_tool(tool):
            selected.append(tool)
        elif rfem_enabled and is_rfem_tool(tool):
            selected.append(tool)

    return selected
