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


def load_native_tool_inventory(registry: ToolRegistrySnapshot) -> list[Any]:
    running_provider_ids = {
        provider.id
        for provider in registry.providers
        if provider.kind == "native" and provider.status == "running"
    }
    registered_names = {
        tool.name
        for tool in registry.tools
        if tool.kind == "native" and tool.provider in running_provider_ids
    }
    return [
        factory()
        for name, factory in NATIVE_TOOL_FACTORIES.items()
        if name in registered_names
    ]


def load_frontend_tool_inventory(registry: ToolRegistrySnapshot) -> list[Any]:
    running_provider_ids = {
        provider.id
        for provider in registry.providers
        if provider.kind == "frontend" and provider.status == "running"
    }
    registered_names = {
        tool.name
        for tool in registry.tools
        if tool.kind == "frontend" and tool.provider in running_provider_ids
    }
    return create_frontend_tools(registered_names)
