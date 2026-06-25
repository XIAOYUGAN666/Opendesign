from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.agent.tools.runtime_state import ToolRuntimeState
from app.tools.frontend.registry import create_frontend_tools
from app.tools.native.web_search import create_web_search_tool


NativeToolFactory = Callable[[], Any]

NATIVE_TOOL_FACTORIES: dict[str, NativeToolFactory] = {
    "web_search": create_web_search_tool,
}


def load_native_tool_inventory(runtime: ToolRuntimeState) -> list[Any]:
    registered_names = {
        tool.toolName
        for tool in runtime.tools
        if tool.execution == "server"
    }
    return [
        factory()
        for name, factory in NATIVE_TOOL_FACTORIES.items()
        if name in registered_names
    ]


def load_frontend_tool_inventory(runtime: ToolRuntimeState) -> list[Any]:
    registered_names = {
        tool.toolName
        for tool in runtime.tools
        if tool.execution == "client"
    }
    return create_frontend_tools(registered_names)
