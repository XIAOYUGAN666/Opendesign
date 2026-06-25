from __future__ import annotations

from pydantic import BaseModel, Field

from app.agent.policy.models import TaskClass


class RequiredCapability(BaseModel):
    domain: str
    actions: list[str] = Field(min_length=1)
    preferredCapabilityIds: list[str] = Field(default_factory=list)


def detect_required_capabilities(task_class: TaskClass) -> list[RequiredCapability]:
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
