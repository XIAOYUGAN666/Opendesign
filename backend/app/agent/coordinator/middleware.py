"""
Agent 中间件（Middleware）模块。

包含拦截和修改 Agent 请求的中间件（如 `RunScopedMcpToolsMiddleware`），
用于在运行时动态注入、过滤或修改可用的工具集，
从而实现细粒度的运行时能力控制。
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ToolCallRequest
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool

from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.tooling.catalog import is_mcp_tool
from app.modules.connectors.agent_tools import load_tools_for_connectors, load_tools_for_thread
from app.platform.config import SETTINGS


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


def _context_list(
    context: OpenDesignRunContext | Mapping[str, Any],
    name: str,
) -> tuple[str, ...]:
    if isinstance(context, Mapping):
        value = context.get(name)
    else:
        value = getattr(context, name, ())
    if not isinstance(value, list | tuple):
        return ()
    cleaned: list[str] = []
    for item in value:
        text = str(item or "").strip()
        if text and text not in cleaned:
            cleaned.append(text)
    return tuple(cleaned)


def _context_text(
    context: OpenDesignRunContext | Mapping[str, Any],
    name: str,
) -> str:
    if isinstance(context, Mapping):
        value = context.get(name)
    else:
        value = getattr(context, name, "")
    return str(value or "").strip()


def enabled_mcp_snapshot(
    context: OpenDesignRunContext | Mapping[str, Any],
) -> dict[str, list[str]]:
    return {
        "enabled_mcp_servers": list(_context_list(context, "enabled_mcp_servers")),
        "enabled_tool_groups": list(_context_list(context, "enabled_tool_groups")),
    }


def _tool_group(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        value = metadata.get("tool_group") or metadata.get("opendesign_tool_group")
        if value:
            return str(value)
    return str(getattr(tool, "name", ""))


def _tool_filter_keys(tool: BaseTool) -> set[str]:
    keys = {str(getattr(tool, "name", "") or "")}
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        canonical_name = metadata.get("canonical_name")
        if canonical_name:
            keys.add(str(canonical_name))
    group = _tool_group(tool)
    if group:
        keys.add(group)
    return {key for key in keys if key}


def _tool_server(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        value = metadata.get("mcp_server") or metadata.get("connector_id")
        if value:
            return str(value)
    return ""


def filter_tools_for_context(
    tools: Sequence[BaseTool],
    context: OpenDesignRunContext | Mapping[str, Any],
) -> list[BaseTool]:
    enabled_servers = set(_context_list(context, "enabled_mcp_servers"))
    if not enabled_servers:
        return []
    enabled_groups = set(_context_list(context, "enabled_tool_groups"))
    selected: list[BaseTool] = []
    for tool in tools:
        server = _tool_server(tool)
        if server not in enabled_servers:
            continue
        if enabled_groups and enabled_groups.isdisjoint(_tool_filter_keys(tool)):
            continue
        selected.append(tool)
    return selected


def _run_async(awaitable: Any) -> Any:
    skip_var = None
    skip_token = None
    try:
        from blockbuster.blockbuster import blockbuster_skip

        skip_var = blockbuster_skip
        skip_token = skip_var.set(True)
    except Exception:
        skip_var = None
    try:
        return asyncio.run(awaitable)
    finally:
        if skip_var is not None and skip_token is not None:
            skip_var.reset(skip_token)


class RunScopedMcpToolsMiddleware(AgentMiddleware):
    def __init__(self, *, allowed_tool_names: Sequence[str] = ()) -> None:
        self.allowed_tool_names = frozenset(str(name) for name in allowed_tool_names)
        self._cache: dict[str, McpToolBundle] = {}

    async def _bundle_for_context(
        self,
        context: OpenDesignRunContext | Mapping[str, Any],
    ) -> McpToolBundle:
        thread_id = _context_text(context, "thread_id")
        enabled_servers = _context_list(context, "enabled_mcp_servers")
        enabled_groups = _context_list(context, "enabled_tool_groups")
        key = "\n".join(
            (
                thread_id,
                "\x1f".join(enabled_servers),
                "\x1f".join(enabled_groups),
            )
        )
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        if not self.allowed_tool_names or not enabled_servers:
            bundle = McpToolBundle(())
            self._cache[key] = bundle
            return bundle
        tools = (
            await load_tools_for_thread(SETTINGS, thread_id)
            if thread_id
            else await load_tools_for_connectors(SETTINGS, list(enabled_servers))
        )
        selected = [
            tool
            for tool in filter_tools_for_context(tools, context)
            if not self.allowed_tool_names.isdisjoint(_tool_filter_keys(tool))
        ]
        bundle = McpToolBundle(selected)
        self._cache[key] = bundle
        return bundle

    def _bundle_for_context_sync(
        self,
        context: OpenDesignRunContext | Mapping[str, Any],
    ) -> McpToolBundle:
        thread_id = _context_text(context, "thread_id")
        enabled_servers = _context_list(context, "enabled_mcp_servers")
        enabled_groups = _context_list(context, "enabled_tool_groups")
        key = "\n".join(
            (
                thread_id,
                "\x1f".join(enabled_servers),
                "\x1f".join(enabled_groups),
            )
        )
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        if not self.allowed_tool_names or not enabled_servers:
            bundle = McpToolBundle(())
            self._cache[key] = bundle
            return bundle
        tools = (
            _run_async(load_tools_for_thread(SETTINGS, thread_id))
            if thread_id
            else _run_async(load_tools_for_connectors(SETTINGS, list(enabled_servers)))
        )
        selected = [
            tool
            for tool in filter_tools_for_context(tools, context)
            if not self.allowed_tool_names.isdisjoint(_tool_filter_keys(tool))
        ]
        bundle = McpToolBundle(selected)
        self._cache[key] = bundle
        return bundle

    def _snapshot_update(
        self,
        context: object,
    ) -> dict[str, dict[str, list[str]]] | None:
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return None
        return {"mcp_snapshot": enabled_mcp_snapshot(context)}

    def before_agent(
        self,
        state: dict[str, Any],
        runtime: Any,
    ) -> dict[str, dict[str, list[str]]] | None:
        _ = state
        return self._snapshot_update(getattr(runtime, "context", None))

    def before_model(
        self,
        state: dict[str, Any],
        runtime: Any,
    ) -> dict[str, dict[str, list[str]]] | None:
        if isinstance(state, dict) and isinstance(state.get("mcp_snapshot"), dict):
            return None
        return self._snapshot_update(getattr(runtime, "context", None))

    @staticmethod
    def _disabled_mcp_tool_message(tool_call: dict[str, Any]) -> ToolMessage:
        tool_name = str(tool_call.get("name") or "tool")
        return ToolMessage(
            content=f"Tool {tool_name} is not enabled for this run context.",
            name=tool_name,
            tool_call_id=str(tool_call.get("id") or tool_name),
            status="error",
        )

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return await handler(request)
        bundle = await self._bundle_for_context(context)
        if not bundle.tools:
            return await handler(request)
        return await handler(request.override(tools=[*request.tools, *bundle.tools]))

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return handler(request)
        bundle = self._bundle_for_context_sync(context)
        if not bundle.tools:
            return handler(request)
        return handler(request.override(tools=[*request.tools, *bundle.tools]))

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return await handler(request)
        bundle = await self._bundle_for_context(context)
        tool_name = str(request.tool_call.get("name") or "")
        tool = bundle.tool_by_name(tool_name)
        if tool is None:
            if is_mcp_tool(request.tool):
                return self._disabled_mcp_tool_message(request.tool_call)
            return await handler(request)
        return await handler(request.override(tool=tool))

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return handler(request)
        bundle = self._bundle_for_context_sync(context)
        tool_name = str(request.tool_call.get("name") or "")
        tool = bundle.tool_by_name(tool_name)
        if tool is None:
            if is_mcp_tool(request.tool):
                return self._disabled_mcp_tool_message(request.tool_call)
            return handler(request)
        return handler(request.override(tool=tool))
