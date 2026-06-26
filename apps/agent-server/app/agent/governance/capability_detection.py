from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.agent.policy.models import TaskClass


class RequiredCapability(BaseModel):
    domain: str
    actions: list[str] = Field(min_length=1)
    preferredCapabilityIds: list[str] = Field(default_factory=list)


def detect_required_capabilities(
    task_class: TaskClass,
    *,
    normalized_intent: dict[str, Any] | None = None,
) -> list[RequiredCapability]:
    if task_class == "current_lookup":
        return [
            RequiredCapability(
                domain="web",
                actions=["search"],
                preferredCapabilityIds=["web_search"],
            )
        ]
    if task_class == "status_query":
        return [
            RequiredCapability(
                domain="system",
                actions=["read"],
                preferredCapabilityIds=["system_status"],
            )
        ]
    if task_class == "software_read":
        return [
            RequiredCapability(
                domain="engineering_software",
                actions=["read"],
            )
        ]
    if task_class == "software_write":
        if _is_rfem_intent(normalized_intent):
            return [
                RequiredCapability(
                    domain="engineering_software",
                    actions=["read", "create"],
                    preferredCapabilityIds=["rfem_modeling"],
                )
            ]
        return [
            RequiredCapability(
                domain="engineering_software",
                actions=["create", "update"],
            )
        ]
    if task_class == "software_execute":
        return [
            RequiredCapability(
                domain="engineering_software",
                actions=["execute"],
            )
        ]
    if task_class == "software_export":
        return [
            RequiredCapability(
                domain="engineering_software",
                actions=["export"],
            )
        ]
    if task_class == "workspace_file":
        return [
            RequiredCapability(
                domain="workspace",
                actions=["read", "write"],
            )
        ]
    return []


def _is_rfem_intent(normalized_intent: dict[str, Any] | None) -> bool:
    return isinstance(normalized_intent, dict) and normalized_intent.get(
        "targetSystem"
    ) == "rfem"
