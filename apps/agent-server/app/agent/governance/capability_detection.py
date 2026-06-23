from __future__ import annotations

from app.agent.policy.models import TaskClass


def detect_required_capabilities(task_class: TaskClass) -> list[str]:
    if task_class == "current_lookup":
        return ["web_search"]
    if task_class == "status_query":
        return ["system_status"]
    return []
