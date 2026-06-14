from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ToolCallRequest
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool

from app.agent.coordinator.context import OpenDesignRunContext
from app.capabilities.catalog import (
    is_compact_tool,
    is_dlubal_knowledge_tool,
    is_load_skill_tool,
    is_mcp_tool,
    is_task_system_tool,
    is_task_tool,
    is_team_tool,
    is_todo_write_tool,
    is_web_search_tool,
)


@dataclass(frozen=True, slots=True)
class CoordinatorToolGroups:
    coordinator_tools: list[BaseTool]
    knowledge_tools: list[BaseTool]
    rfem_tools: list[BaseTool]
    attachment_tools: list[BaseTool]
    high_risk_tools: list[BaseTool]


def _group(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        return str(metadata.get("opendesign_tool_group") or metadata.get("tool_group") or "")
    return ""


def _risk(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        return str(metadata.get("risk_level") or "").lower()
    return ""


def _tool_name(tool: BaseTool | dict[str, Any] | None) -> str:
    if isinstance(tool, dict):
        function = tool.get("function")
        if isinstance(function, dict):
            return str(function.get("name") or "").strip()
        return str(tool.get("name") or "").strip()
    return str(getattr(tool, "name", "") or "").strip()


def _tool_description(tool: BaseTool | dict[str, Any] | None) -> str:
    if isinstance(tool, dict):
        function = tool.get("function")
        if isinstance(function, dict):
            return str(function.get("description") or "").strip()
        return str(tool.get("description") or "").strip()
    return str(getattr(tool, "description", "") or "").strip()


def _is_web_search_tool(tool: BaseTool | dict[str, Any] | None) -> bool:
    if is_web_search_tool(tool):
        return True
    name = _tool_name(tool).lower()
    description = _tool_description(tool).lower()
    return (
        name.startswith("tavily")
        or "web search" in description
        or "search the web" in description
    )


def _is_dlubal_knowledge_tool(tool: BaseTool | dict[str, Any] | None) -> bool:
    return is_dlubal_knowledge_tool(tool) or _tool_name(tool) == "search_dlubal_knowledge"


def tool_enabled_for_run_context(
    tool: BaseTool | dict[str, Any],
    context: OpenDesignRunContext | Mapping[str, Any],
) -> bool:
    if _is_web_search_tool(tool):
        return _capability_flag(context, "web_search_enabled")
    if _is_dlubal_knowledge_tool(tool):
        return _capability_flag(context, "dlubal_knowledge_enabled")
    return True


def _capability_flag(
    context: OpenDesignRunContext | Mapping[str, Any],
    name: str,
) -> bool:
    if isinstance(context, Mapping):
        value = context.get(name, False)
    else:
        value = getattr(context, name, False)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def filter_tools_for_run_context(
    tools: list[BaseTool | dict[str, Any]],
    context: OpenDesignRunContext | Mapping[str, Any],
) -> list[BaseTool | dict[str, Any]]:
    return [tool for tool in tools if tool_enabled_for_run_context(tool, context)]


def _disabled_tool_message(
    *,
    tool: BaseTool,
    tool_call: dict[str, Any],
) -> ToolMessage:
    tool_name = _tool_name(tool) or str(tool_call.get("name") or "tool")
    return ToolMessage(
        content=f"Tool {tool_name} is disabled for this run context.",
        name=tool_name,
        tool_call_id=str(tool_call.get("id") or tool_name),
        status="error",
    )


class CapabilityScopedToolsMiddleware(AgentMiddleware):
    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return handler(request)
        return handler(
            request.override(tools=filter_tools_for_run_context(request.tools, context))
        )

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return await handler(request)
        return await handler(
            request.override(tools=filter_tools_for_run_context(request.tools, context))
        )

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return handler(request)
        tool = request.tool
        if tool is None or tool_enabled_for_run_context(tool, context):
            return handler(request)
        return _disabled_tool_message(tool=tool, tool_call=request.tool_call)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Any],
    ) -> Any:
        context = request.runtime.context
        if not isinstance(context, (OpenDesignRunContext, Mapping)):
            return await handler(request)
        tool = request.tool
        if tool is None or tool_enabled_for_run_context(tool, context):
            return await handler(request)
        return _disabled_tool_message(tool=tool, tool_call=request.tool_call)


def _is_legacy_harness_tool(tool: BaseTool) -> bool:
    return any(
        predicate(tool)
        for predicate in [
            is_compact_tool,
            is_load_skill_tool,
            is_task_system_tool,
            is_task_tool,
            is_team_tool,
            is_todo_write_tool,
        ]
    )


def group_tools_for_coordinator(tools: list[BaseTool]) -> CoordinatorToolGroups:
    coordinator: list[BaseTool] = []
    knowledge: list[BaseTool] = []
    rfem: list[BaseTool] = []
    attachments: list[BaseTool] = []
    high_risk: list[BaseTool] = []
    for tool in tools:
        if _is_legacy_harness_tool(tool):
            continue
        if _risk(tool) == "high":
            high_risk.append(tool)
        if is_mcp_tool(tool):
            continue
        group = _group(tool)
        if group in {"dlubal_knowledge", "knowledge"}:
            knowledge.append(tool)
        elif group.startswith("rfem"):
            rfem.append(tool)
        elif group == "attachments":
            attachments.append(tool)
        else:
            coordinator.append(tool)
    return CoordinatorToolGroups(
        coordinator_tools=coordinator,
        knowledge_tools=knowledge,
        rfem_tools=rfem,
        attachment_tools=attachments,
        high_risk_tools=high_risk,
    )
