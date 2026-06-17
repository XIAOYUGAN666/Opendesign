"""
运行时上下文（Runtime Context）模块。

定义了 `OpenDesignRunContext` 数据类，用于在 Agent 执行周期内传递上下文信息，
例如当前用户 ID、工作空间、权限、选定的模型以及启用的功能标识，
确保 Agent 在正确的租户和权限边界内运行。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.platform.context import RequestContext


@dataclass(frozen=True, slots=True)
class OpenDesignRunContext:
    """
    OpenDesign 执行期运行时上下文。

    此数据类是只读的（frozen），确保在整个 Agent 执行链条中，
    租户边界（user_id, organization_id）和权限配置不可被篡改。
    它负责将上游的认证和环境信息透传给底层的工具与模型调度层。
    """
    user_id: str = "local-user"
    organization_id: str = "local-organization"
    workspace_id: str = "local-workspace"
    project_id: str = "local-project"
    thread_id: str = ""
    permissions: frozenset[str] = frozenset()
    model: str = ""
    web_search_enabled: bool = False
    knowledge_enabled: bool = False
    enabled_mcp_servers: Sequence[str] = ()
    enabled_tool_groups: Sequence[str] = ()

    def request_context(self) -> RequestContext:
        return RequestContext(
            user_id=self.user_id,
            organization_id=self.organization_id,
            workspace_id=self.workspace_id,
            permissions=self.permissions,
        )

    def agent_server_metadata(self) -> dict[str, str]:
        return self.request_context().agent_server_metadata(project_id=self.project_id)


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _clean_tuple(value: Any) -> Sequence[str]:
    if not isinstance(value, list | tuple):
        return ()
    result: list[str] = []
    for item in value:
        text = _clean_text(item)
        if text and text not in result:
            result.append(text)
    return tuple(result)


def _clean_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def context_from_submit(
    runtime_context: dict[str, Any] | None,
    state: dict[str, Any] | None,
    settings: Any,
) -> OpenDesignRunContext:
    raw_context = runtime_context or {}
    default_model = _clean_text(getattr(settings, "default_model", "")) or "openai:gpt-5.4-mini"
    model = _clean_text(raw_context.get("model")) or default_model
    return OpenDesignRunContext(
        user_id=_clean_text(raw_context.get("user_id")) or "local-user",
        organization_id=(_clean_text(raw_context.get("organization_id")) or "local-organization"),
        workspace_id=_clean_text(raw_context.get("workspace_id")) or "local-workspace",
        project_id=_clean_text(raw_context.get("project_id")) or "local-project",
        thread_id=_clean_text(raw_context.get("thread_id")),
        permissions=frozenset(_clean_tuple(raw_context.get("permissions"))),
        model=model,
        web_search_enabled=_clean_bool(raw_context.get("web_search_enabled")),
        knowledge_enabled=_clean_bool(raw_context.get("knowledge_enabled")),
        enabled_mcp_servers=_clean_tuple(raw_context.get("enabled_mcp_servers")),
        enabled_tool_groups=_clean_tuple(raw_context.get("enabled_tool_groups")),
    )
