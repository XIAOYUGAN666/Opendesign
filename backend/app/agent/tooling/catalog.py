"""Agent tool catalog and metadata helpers."""

from __future__ import annotations

import warnings
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.tools import BaseTool

from app.integrations.mcp import (
    MCP_CONNECT_TOOL_NAME,
    MCP_ENABLED_SERVERS_STATE_KEY,
    MCP_LIST_SERVERS_TOOL_NAME,
    parse_mcp_tool_name,
)

ToolSource = Literal["builtin", "mcp", "rag", "web", "unknown"]
ToolRiskLevel = Literal["read", "high"]

KNOWLEDGE_TOOL_NAME = "search_knowledge"
TODO_WRITE_TOOL_NAME = "todo_write"
DEEP_AGENT_TODO_TOOL_NAME = "write_todos"
TASK_TOOL_NAME = "task"
LOAD_SKILL_TOOL_NAME = "load_skill"
COMPACT_TOOL_NAMES = frozenset({"compact", "compact_context"})
TASK_SYSTEM_TOOL_NAMES = frozenset(
    {
        "task_create",
        "task_update",
        "task_list",
        "task_get",
        "task_claim",
        "task_complete",
    }
)
TEAM_CHECK_INBOX_TOOL_NAME = "team_check_inbox"
TEAM_TOOL_NAMES = frozenset(
    {
        "team_spawn_teammate",
        "team_send_message",
        "team_check_inbox",
        "team_request_shutdown",
        "team_request_plan",
        "team_review_plan",
        "team_review_permission",
        "team_respond_protocol",
    }
)
LEGACY_DEEP_AGENT_REPLACED_TOOL_NAMES = frozenset(
    {
        *COMPACT_TOOL_NAMES,
        LOAD_SKILL_TOOL_NAME,
        TASK_TOOL_NAME,
        *TASK_SYSTEM_TOOL_NAMES,
        *TEAM_TOOL_NAMES,
        TODO_WRITE_TOOL_NAME,
        DEEP_AGENT_TODO_TOOL_NAME,
    }
)


@dataclass(frozen=True, slots=True)
class AgentToolDescriptor:
    """Metadata wrapper for a LangChain tool exposed to the agent."""
    tool: BaseTool
    name: str
    source: ToolSource
    group: str
    risk_level: ToolRiskLevel
    read_only: bool
    requires_flag: str | None = None
    requires_confirmation: bool = False
    enabled_by_default: bool = False
    profile: str | None = None
    description: str = ""

    def is_enabled_for_state(self, state: dict[str, Any]) -> bool:
        # 兼容性处理：由于 MCP 连接器的数据结构经历了多次重构，
        # state.get("mcp") 可能是新的字典结构，也可能是基于旧版
        # MCP_ENABLED_SERVERS_STATE_KEY 的简单列表。
        # 这里必须同时兼容两种取值路径，以保证旧会话数据平滑过渡。
        if self.source == "mcp":
            snapshot = state.get("mcp")
            if isinstance(snapshot, dict):
                enabled_connectors = {
                    str(name) for name in snapshot.get("enabled_connectors") or []
                }
                if self.group not in enabled_connectors:
                    return self.enabled_by_default
                enabled_tools = {str(name) for name in snapshot.get("enabled_tools") or []}
                return self.name in enabled_tools if enabled_tools else True
            enabled_servers = {str(name) for name in state.get(MCP_ENABLED_SERVERS_STATE_KEY) or []}
            if self.group in enabled_servers:
                return True
            return self.enabled_by_default
        if self.requires_flag is not None:
            return bool(state.get(self.requires_flag, False))
        return self.enabled_by_default


class AgentToolCatalog:
    """Registry of all prebuilt tools and their agent-facing metadata."""
    def __init__(
        self,
        descriptors: Iterable[AgentToolDescriptor] = (),
    ) -> None:
        self._descriptors = list(descriptors)

    @property
    def descriptors(self) -> list[AgentToolDescriptor]:
        return list(self._descriptors)

    @property
    def tools(self) -> list[BaseTool]:
        return [descriptor.tool for descriptor in self._descriptors]

    def descriptors_by_name(self) -> dict[str, AgentToolDescriptor]:
        return {descriptor.name: descriptor for descriptor in self._descriptors}

    def register(
        self,
        tool: BaseTool,
        *,
        source: ToolSource | None = None,
        group: str | None = None,
        requires_flag: str | None = None,
        risk_level: ToolRiskLevel | None = None,
        read_only: bool | None = None,
        requires_confirmation: bool | None = None,
        enabled_by_default: bool | None = None,
    ) -> AgentToolDescriptor:
        descriptor = describe_tool(
            tool,
            source=source,
            group=group,
            requires_flag=requires_flag,
            risk_level=risk_level,
            read_only=read_only,
            requires_confirmation=requires_confirmation,
            enabled_by_default=enabled_by_default,
        )
        self._descriptors.append(descriptor)
        return descriptor

    def register_many(
        self,
        tools: Iterable[BaseTool],
        **metadata: Any,
    ) -> list[AgentToolDescriptor]:
        return [self.register(tool, **metadata) for tool in tools]

    def select(
        self,
        *,
        state: dict[str, Any],
        intent_tools: Sequence[BaseTool] = (),
    ) -> list[BaseTool]:
        warnings.warn(
            "AgentToolCatalog.select() is retained only for backward compatibility. "
            "Runtime tool filtering belongs in coordinator middleware.",
            DeprecationWarning,
            stacklevel=2,
        )
        intent_tool_ids = {id(tool) for tool in intent_tools}
        selected: list[BaseTool] = []
        for descriptor in self._descriptors:
            if not descriptor.is_enabled_for_state(state):
                continue
            if descriptor.source == "web" and id(descriptor.tool) not in intent_tool_ids:
                continue
            selected.append(descriptor.tool)
        return selected

    @classmethod
    def from_tools(
        cls,
        tools: Sequence[BaseTool],
        *,
        web_tools: Sequence[BaseTool] = (),
    ) -> AgentToolCatalog:
        catalog = cls()
        web_tool_ids = {id(tool) for tool in web_tools}
        for tool in tools:
            if is_mcp_tool(tool):
                catalog.register(tool)
            elif id(tool) in web_tool_ids or is_web_search_tool(tool):
                catalog.register(
                    tool,
                    source="web",
                    group="web_search",
                    requires_flag="web_search_enabled",
                    risk_level="read",
                    read_only=True,
                    enabled_by_default=False,
                )
            else:
                catalog.register(tool)
        return catalog


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", "") or "")


def is_knowledge_tool(tool: Any) -> bool:
    return _tool_name(tool) == KNOWLEDGE_TOOL_NAME


def is_todo_write_tool(tool: Any) -> bool:
    return _tool_name(tool) in {TODO_WRITE_TOOL_NAME, DEEP_AGENT_TODO_TOOL_NAME}


def is_task_tool(tool: Any) -> bool:
    return _tool_name(tool) == TASK_TOOL_NAME


def is_task_system_tool(tool: Any) -> bool:
    return _tool_name(tool) in TASK_SYSTEM_TOOL_NAMES


def is_load_skill_tool(tool: Any) -> bool:
    return _tool_name(tool) == LOAD_SKILL_TOOL_NAME


def is_compact_tool(tool: Any) -> bool:
    return _tool_name(tool) in COMPACT_TOOL_NAMES


def is_team_tool(tool: Any) -> bool:
    return _tool_name(tool) in TEAM_TOOL_NAMES


def is_legacy_deep_agent_replaced_tool(tool: Any) -> bool:
    return _tool_name(tool) in LEGACY_DEEP_AGENT_REPLACED_TOOL_NAMES


def is_web_search_tool(tool: Any) -> bool:
    name = str(getattr(tool, "name", "") or "").lower()
    description = str(getattr(tool, "description", "") or "").lower()
    return (
        name.startswith("tavily") or "web search" in description or "search the web" in description
    )


def is_mcp_control_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") in {
        MCP_CONNECT_TOOL_NAME,
        MCP_LIST_SERVERS_TOOL_NAME,
    }


def is_mcp_runtime_status_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") in {
        "mcp_list_connectors",
        "mcp_get_connector_status",
        "mcp_get_thread_settings",
    }


def _tool_metadata(tool: Any) -> dict[str, Any]:
    metadata = getattr(tool, "metadata", None)
    return dict(metadata) if isinstance(metadata, dict) else {}


def _metadata_bool(metadata: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key not in metadata:
            continue
        value = metadata[key]
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
    return None


def _mcp_server_name(tool: Any) -> str | None:
    metadata = _tool_metadata(tool)
    server = metadata.get("connector_id") or metadata.get("mcp_server") or metadata.get("server")
    if isinstance(server, str) and server.strip():
        return server.strip()
    parsed = parse_mcp_tool_name(str(getattr(tool, "name", "") or ""))
    if parsed is not None:
        return parsed[0]
    return None


def is_mcp_tool(tool: Any, source: ToolSource | None = None) -> bool:
    if source == "mcp":
        return True
    if _mcp_server_name(tool) is not None:
        return True
    return False


def _mcp_read_only(tool: Any) -> bool:
    metadata = _tool_metadata(tool)
    read_only = _metadata_bool(
        metadata,
        "readOnlyHint",
        "read_only",
        "readOnly",
        "readonly",
    )
    if read_only is not None:
        return read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return not destructive
    return False


def describe_tool(
    tool: BaseTool,
    *,
    source: ToolSource | None = None,
    group: str | None = None,
    requires_flag: str | None = None,
    risk_level: ToolRiskLevel | None = None,
    read_only: bool | None = None,
    requires_confirmation: bool | None = None,
    enabled_by_default: bool | None = None,
) -> AgentToolDescriptor:
    name = str(getattr(tool, "name", "") or "")
    description = str(getattr(tool, "description", "") or "")

    if is_mcp_control_tool(tool):
        return AgentToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "mcp",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_mcp_runtime_status_tool(tool):
        return AgentToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "mcp",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_knowledge_tool(tool):
        return AgentToolDescriptor(
            tool=tool,
            name=name,
            source=source or "rag",
            group=group or "knowledge",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag or "knowledge_enabled",
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=False if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_mcp_tool(tool, source):
        metadata = _tool_metadata(tool)
        server_name = _mcp_server_name(tool) or group or "mcp"
        metadata_risk = str(metadata.get("risk_level") or "").strip().lower()
        inferred_read_only = _mcp_read_only(tool)
        inferred_risk: ToolRiskLevel = (
            "high"
            if metadata_risk == "high"
            else ("read" if metadata_risk == "read" or inferred_read_only else "high")
        )
        descriptor_risk = risk_level or inferred_risk
        metadata_confirmation = _metadata_bool(
            metadata,
            "requires_confirmation",
            "requiresConfirmation",
        )
        metadata_enabled = _metadata_bool(
            metadata,
            "enabled_by_default",
            "enabledByDefault",
            "mcp_enabled_by_default",
        )
        metadata_profile = metadata.get("profile")
        return AgentToolDescriptor(
            tool=tool,
            name=name,
            source="mcp",
            group=group or server_name,
            risk_level=descriptor_risk,
            read_only=inferred_read_only if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=(
                requires_confirmation
                if requires_confirmation is not None
                else (
                    True
                    if descriptor_risk == "high"
                    else (False if metadata_confirmation is None else metadata_confirmation)
                )
            ),
            enabled_by_default=(
                (False if metadata_enabled is None else metadata_enabled)
                if enabled_by_default is None
                else enabled_by_default
            ),
            profile=str(metadata_profile).strip() if metadata_profile else None,
            description=description,
        )

    if source == "web":
        return AgentToolDescriptor(
            tool=tool,
            name=name,
            source="web",
            group=group or "web_search",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag or "web_search_enabled",
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=False if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    return AgentToolDescriptor(
        tool=tool,
        name=name,
        source=source or "unknown",
        group=group or ("mcp" if source == "mcp" else "unknown"),
        risk_level=risk_level or "high",
        read_only=False if read_only is None else read_only,
        requires_flag=requires_flag,
        requires_confirmation=False if requires_confirmation is None else requires_confirmation,
        enabled_by_default=False if enabled_by_default is None else enabled_by_default,
        description=description,
    )
