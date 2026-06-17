from __future__ import annotations

from typing import Any

from app.tool_registry.schema import ToolSnapshot


def build_interrupt_policy(tools: list[ToolSnapshot]) -> dict[str, dict[str, Any]]:
    policy: dict[str, dict[str, Any]] = {}
    for tool in tools:
        if not tool.enabled or not tool.interrupt.required:
            continue
        policy[tool.name] = {
            "allowed_decisions": tool.interrupt.allowedDecisions,
            "description": tool.interrupt.description,
        }
    return policy
