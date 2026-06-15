from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class OpenDesignRunContext:
    user_id: str = "local-user"
    project_id: str = "local-project"
    model: str = ""
    web_search_enabled: bool = False
    dlubal_knowledge_enabled: bool = False
    enabled_mcp_servers: Sequence[str] = ()
    enabled_tool_groups: Sequence[str] = ()
    attachment_refs: Sequence[str] = ()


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
        project_id=_clean_text(raw_context.get("project_id")) or "local-project",
        model=model,
        web_search_enabled=_clean_bool(raw_context.get("web_search_enabled")),
        dlubal_knowledge_enabled=_clean_bool(raw_context.get("dlubal_knowledge_enabled")),
        enabled_mcp_servers=_clean_tuple(raw_context.get("enabled_mcp_servers")),
        enabled_tool_groups=_clean_tuple(raw_context.get("enabled_tool_groups")),
        attachment_refs=_clean_tuple(raw_context.get("attachment_refs")),
    )
