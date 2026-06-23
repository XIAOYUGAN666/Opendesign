from __future__ import annotations


def select_route(task_class: str) -> str:
    if task_class == "status_query":
        return "provider_status"
    if task_class == "current_lookup":
        return "current_lookup"
    return "deep_agent"
