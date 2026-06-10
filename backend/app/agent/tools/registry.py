from __future__ import annotations

import asyncio
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.tools import BaseTool

from app.agent.runtime.task_system import AgentTaskStore
from app.agent.tools.compact import COMPACT_TOOL_NAME, build_compact_tool
from app.agent.tools.mcp import (
    MCP_CONNECT_TOOL_NAME,
    MCP_ENABLED_SERVERS_STATE_KEY,
    MCP_LIST_SERVERS_TOOL_NAME,
    build_mcp_control_tools,
    parse_mcp_tool_name,
)
from app.agent.tools.skills import (
    LOAD_SKILL_TOOL_NAME,
    SkillRegistry,
    build_load_skill_tool,
    default_skills_dir,
)
from app.agent.tools.task_system import (
    TASK_SYSTEM_TOOL_NAMES,
    build_task_system_tools,
    default_task_system_db_path,
)
from app.agent.tools.tasks import TASK_TOOL_NAME, TaskExecutor, build_task_tool
from app.agent.tools.team import (
    TEAM_CHECK_INBOX_TOOL_NAME,
    TEAM_TOOL_NAMES,
    build_team_tools,
)
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME, build_todo_write_tool
from app.agent.tools.web_search import build_web_search_tools
from app.attachments.store import AttachmentStore
from app.attachments.tools import build_attachment_tools
from app.knowledge.tools import build_dlubal_knowledge_tool
from app.runtime.config import AppSettings

ToolSource = Literal["builtin", "mcp", "rag", "web", "unknown"]
ToolRiskLevel = Literal["read", "high"]

DLUBAL_KNOWLEDGE_TOOL_NAME = "search_dlubal_knowledge"


@dataclass(frozen=True, slots=True)
class ToolDescriptor:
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


class ToolRegistry:
    def __init__(
        self,
        descriptors: Iterable[ToolDescriptor] = (),
    ) -> None:
        self._descriptors = list(descriptors)

    @property
    def descriptors(self) -> list[ToolDescriptor]:
        return list(self._descriptors)

    @property
    def tools(self) -> list[BaseTool]:
        return [descriptor.tool for descriptor in self._descriptors]

    def descriptors_by_name(self) -> dict[str, ToolDescriptor]:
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
    ) -> ToolDescriptor:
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
    ) -> list[ToolDescriptor]:
        return [self.register(tool, **metadata) for tool in tools]

    def select(
        self,
        *,
        state: dict[str, Any],
        intent_tools: Sequence[BaseTool] = (),
    ) -> list[BaseTool]:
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
    ) -> ToolRegistry:
        registry = cls()
        web_tool_ids = {id(tool) for tool in web_tools}
        for tool in tools:
            if is_mcp_tool(tool):
                registry.register(tool)
            elif id(tool) in web_tool_ids or is_web_search_tool(tool):
                registry.register(
                    tool,
                    source="web",
                    group="web_search",
                    requires_flag="web_search_enabled",
                    risk_level="read",
                    read_only=True,
                    enabled_by_default=False,
                )
            else:
                registry.register(tool)
        return registry


def is_dlubal_knowledge_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") == DLUBAL_KNOWLEDGE_TOOL_NAME


def is_todo_write_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") == TODO_WRITE_TOOL_NAME


def is_task_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") == TASK_TOOL_NAME


def is_task_system_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") in TASK_SYSTEM_TOOL_NAMES


def is_load_skill_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") == LOAD_SKILL_TOOL_NAME


def is_compact_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") == COMPACT_TOOL_NAME


def is_team_tool(tool: Any) -> bool:
    return str(getattr(tool, "name", "") or "") in TEAM_TOOL_NAMES


def is_web_search_tool(tool: Any) -> bool:
    name = str(getattr(tool, "name", "") or "").lower()
    description = str(getattr(tool, "description", "") or "").lower()
    return (
        name.startswith("tavily")
        or "web search" in description
        or "search the web" in description
    )


def is_attachment_tool(tool: Any) -> bool:
    metadata = _tool_metadata(tool)
    return _metadata_bool(metadata, "opendesign_attachment_tool") is True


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
) -> ToolDescriptor:
    name = str(getattr(tool, "name", "") or "")
    description = str(getattr(tool, "description", "") or "")

    if is_load_skill_tool(tool):
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "knowledge",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_mcp_control_tool(tool):
        return ToolDescriptor(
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
        return ToolDescriptor(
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

    if is_compact_tool(tool):
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "context",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_team_tool(tool):
        read_only_team_tool = name == TEAM_CHECK_INBOX_TOOL_NAME
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "team",
            risk_level=risk_level or "read",
            read_only=read_only_team_tool if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_task_tool(tool):
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "delegation",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_task_system_tool(tool):
        read_only_task_tool = name in {"task_list", "task_get"}
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "task_system",
            risk_level=risk_level or "read",
            read_only=read_only_task_tool if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_todo_write_tool(tool):
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=group or "planning",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag,
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=True if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_dlubal_knowledge_tool(tool):
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "rag",
            group=group or "dlubal_knowledge",
            risk_level=risk_level or "read",
            read_only=True if read_only is None else read_only,
            requires_flag=requires_flag or "dlubal_knowledge_enabled",
            requires_confirmation=False if requires_confirmation is None else requires_confirmation,
            enabled_by_default=False if enabled_by_default is None else enabled_by_default,
            description=description,
        )

    if is_attachment_tool(tool):
        metadata = _tool_metadata(tool)
        generic_builtin_metadata = source == "builtin" and group == "builtin"
        metadata_read_only = _metadata_bool(metadata, "read_only", "readOnlyHint")
        metadata_confirmation = _metadata_bool(
            metadata,
            "requires_confirmation",
            "requiresConfirmation",
        )
        metadata_enabled = _metadata_bool(
            metadata,
            "enabled_by_default",
            "enabledByDefault",
        )
        metadata_risk = str(metadata.get("risk_level") or "").strip().lower()
        inferred_risk: ToolRiskLevel = "high" if metadata_risk == "high" else "read"
        inferred_read_only = True if metadata_read_only is None else metadata_read_only
        inferred_enabled = True if metadata_enabled is None else metadata_enabled
        inferred_confirmation = (
            False if metadata_confirmation is None else metadata_confirmation
        )
        if generic_builtin_metadata:
            descriptor_group = str(metadata.get("opendesign_tool_group") or "attachments")
            descriptor_risk = inferred_risk
            descriptor_read_only = inferred_read_only
        else:
            descriptor_group = group or str(
                metadata.get("opendesign_tool_group") or "attachments"
            )
            descriptor_risk = risk_level or inferred_risk
            descriptor_read_only = read_only if read_only is not None else inferred_read_only
        return ToolDescriptor(
            tool=tool,
            name=name,
            source=source or "builtin",
            group=descriptor_group,
            risk_level=descriptor_risk,
            read_only=descriptor_read_only,
            requires_flag=requires_flag,
            requires_confirmation=(
                requires_confirmation
                if requires_confirmation is not None
                else inferred_confirmation
            ),
            enabled_by_default=(
                enabled_by_default
                if enabled_by_default is not None
                else inferred_enabled
            ),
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
        return ToolDescriptor(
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
        return ToolDescriptor(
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

    return ToolDescriptor(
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


def build_tool_registry(
    *,
    mcp_tools: Sequence[BaseTool] = (),
    web_tools: Sequence[BaseTool] = (),
    dlubal_tools: Sequence[BaseTool] = (),
    builtin_tools: Sequence[BaseTool] = (),
    settings: AppSettings | None = None,
    team_manager: Any | None = None,
    mcp_runtime_service_instance: Any | None = None,
) -> ToolRegistry:
    registry = ToolRegistry()
    task_store = AgentTaskStore(default_task_system_db_path(settings))
    registry.register(build_todo_write_tool())
    skills_dir = getattr(settings, "skills_dir", None)
    if skills_dir is None:
        skills_dir = default_skills_dir()
    registry.register(
        build_load_skill_tool(
            SkillRegistry(skills_dir)
        )
    )
    registry.register(build_compact_tool())
    if settings is not None:
        registry.register_many(
            build_mcp_control_tools(settings),
            source="builtin",
            group="mcp",
            risk_level="read",
            read_only=True,
            enabled_by_default=True,
        )
        from app.mcp_runtime.service import mcp_runtime_service
        from app.mcp_runtime.tools import build_mcp_runtime_status_tools

        runtime_service = mcp_runtime_service_instance or mcp_runtime_service()
        registry.register_many(
            build_mcp_runtime_status_tools(runtime_service),
            source="builtin",
            group="mcp",
            risk_level="read",
            read_only=True,
            enabled_by_default=True,
        )
    registry.register_many(
        build_task_system_tools(task_store),
        source="builtin",
        group="task_system",
    )
    if team_manager is not None:
        registry.register_many(
            build_team_tools(team_manager),
            source="builtin",
            group="team",
        )
    registry.register_many(
        builtin_tools,
        source="builtin",
        group="builtin",
        risk_level="read",
        read_only=True,
        enabled_by_default=True,
    )
    registry.register_many(mcp_tools, source="mcp")
    registry.register_many(
        web_tools,
        source="web",
        group="web_search",
        requires_flag="web_search_enabled",
        risk_level="read",
        read_only=True,
    )
    registry.register_many(
        dlubal_tools,
        source="rag",
        group="dlubal_knowledge",
        requires_flag="dlubal_knowledge_enabled",
        risk_level="read",
        read_only=True,
    )
    registry.register(
        build_task_tool(
            TaskExecutor(
                settings=settings,
                tool_descriptors=registry.descriptors,
            )
        )
    )
    return registry


async def build_runtime_tool_registry(
    settings: AppSettings,
    team_manager: Any | None = None,
) -> ToolRegistry:
    from app.agent.tools.mcp import load_mcp_tools
    from app.mcp_runtime.service import mcp_runtime_service

    mcp_tools = await load_mcp_tools(settings)
    runtime_service = await asyncio.to_thread(mcp_runtime_service)
    web_tools = build_web_search_tools()
    dlubal_tool = build_dlubal_knowledge_tool(settings)
    attachment_tools = build_attachment_tools(
        store=AttachmentStore(settings.attachment_db_path),
        storage_root=settings.attachment_storage_root,
    )
    return build_tool_registry(
        mcp_tools=mcp_tools,
        web_tools=web_tools,
        dlubal_tools=[dlubal_tool],
        builtin_tools=attachment_tools,
        settings=settings,
        team_manager=team_manager,
        mcp_runtime_service_instance=runtime_service,
    )
