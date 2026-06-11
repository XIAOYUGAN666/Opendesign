from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ToolCallRequest
from langchain_core.tools import BaseTool

from app.agent.deep.context import OpenDesignRunContext
from app.agent.tools.mcp import load_tools_for_connectors
from app.runtime.config import SETTINGS


@dataclass(frozen=True, slots=True)
class McpToolBundle:
    tools: Sequence[BaseTool]

    @property
    def tool_names(self) -> set[str]:
        return {str(tool.name) for tool in self.tools}

    def tool_by_name(self, name: str) -> BaseTool | None:
        for tool in self.tools:
            if str(tool.name) == name:
                return tool
        return None


def enabled_mcp_snapshot(context: OpenDesignRunContext) -> dict[str, list[str]]:
    return {
        "enabled_mcp_servers": list(context.enabled_mcp_servers),
        "enabled_tool_groups": list(context.enabled_tool_groups),
    }


def _tool_group(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        value = metadata.get("tool_group") or metadata.get("opendesign_tool_group")
        if value:
            return str(value)
    return str(getattr(tool, "name", ""))


def _tool_server(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        value = metadata.get("mcp_server") or metadata.get("connector_id")
        if value:
            return str(value)
    return ""


def filter_tools_for_context(
    tools: Sequence[BaseTool],
    context: OpenDesignRunContext,
) -> list[BaseTool]:
    enabled_servers = set(context.enabled_mcp_servers)
    enabled_groups = set(context.enabled_tool_groups)
    selected: list[BaseTool] = []
    for tool in tools:
        server = _tool_server(tool)
        group = _tool_group(tool)
        if enabled_servers and server not in enabled_servers:
            continue
        if enabled_groups and group not in enabled_groups:
            continue
        selected.append(tool)
    return selected


class RunScopedMcpToolsMiddleware(AgentMiddleware):
    def __init__(self) -> None:
        self._cache: dict[str, McpToolBundle] = {}

    async def _bundle_for_context(self, context: OpenDesignRunContext) -> McpToolBundle:
        key = "\n".join(
            (
                "\x1f".join(context.enabled_mcp_servers),
                "\x1f".join(context.enabled_tool_groups),
            )
        )
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        tools = await load_tools_for_connectors(SETTINGS, list(context.enabled_mcp_servers))
        selected = filter_tools_for_context(tools, context)
        bundle = McpToolBundle(selected)
        self._cache[key] = bundle
        return bundle

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, OpenDesignRunContext):
            return await handler(request)
        bundle = await self._bundle_for_context(context)
        if not bundle.tools:
            return await handler(request)
        return await handler(request.override(tools=[*request.tools, *bundle.tools]))

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, OpenDesignRunContext):
            return await handler(request)
        bundle = await self._bundle_for_context(context)
        tool_name = str(request.tool_call.get("name") or "")
        tool = bundle.tool_by_name(tool_name)
        if tool is None:
            return await handler(request)
        return await handler(request.override(tool=tool))
