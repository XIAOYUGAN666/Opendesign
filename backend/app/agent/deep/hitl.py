from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool


def _metadata(tool: BaseTool) -> dict[str, Any]:
    raw = getattr(tool, "metadata", None)
    return dict(raw) if isinstance(raw, dict) else {}


def _is_high_risk(tool: BaseTool) -> bool:
    metadata = _metadata(tool)
    risk = str(metadata.get("risk_level") or "").strip().lower()
    if risk == "high":
        return True
    read_only = metadata.get("read_only")
    if isinstance(read_only, bool):
        return not read_only
    return False


def build_interrupt_policy(tools: Sequence[BaseTool]) -> dict[str, dict[str, list[str]]]:
    policy: dict[str, dict[str, list[str]]] = {}
    for tool in tools:
        if _is_high_risk(tool):
            policy[str(tool.name)] = {"allowed_decisions": ["approve", "edit", "reject"]}
    return policy
