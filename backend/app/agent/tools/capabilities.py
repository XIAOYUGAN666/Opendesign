from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool

from app.capabilities.catalog import CapabilityCatalog


def select_tools_for_state(
    *,
    state: dict[str, Any],
    tools: Sequence[BaseTool] = (),
    web_tools: Sequence[BaseTool] = (),
    registry: CapabilityCatalog | None = None,
) -> list[BaseTool]:
    tool_registry = registry or CapabilityCatalog.from_tools(tools, web_tools=web_tools)
    return tool_registry.select(state=state, intent_tools=web_tools)
