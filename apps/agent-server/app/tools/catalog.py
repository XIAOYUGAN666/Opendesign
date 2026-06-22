from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.tool_registry.schema import ToolRegistrySnapshot
from app.tools.frontend.registry import create_frontend_tools
from app.tools.native.web_search import create_web_search_tool


NativeToolFactory = Callable[[], Any]

NATIVE_TOOL_FACTORIES: dict[str, NativeToolFactory] = {
    "web_search": create_web_search_tool,
}


def load_native_tools(registry: ToolRegistrySnapshot) -> list[Any]:
    enabled_names = registry.enabled_native_tool_names()
    return [
        factory()
        for name, factory in NATIVE_TOOL_FACTORIES.items()
        if name in enabled_names
    ]


def load_frontend_tools(registry: ToolRegistrySnapshot) -> list[Any]:
    return create_frontend_tools(registry.enabled_frontend_tool_names())
