from __future__ import annotations

from dataclasses import dataclass

from langchain_core.tools import BaseTool

from app.agent.tools.registry import (
    is_compact_tool,
    is_load_skill_tool,
    is_task_system_tool,
    is_task_tool,
    is_team_tool,
    is_todo_write_tool,
)


@dataclass(frozen=True, slots=True)
class DeepAgentToolGroups:
    coordinator_tools: list[BaseTool]
    knowledge_tools: list[BaseTool]
    rfem_tools: list[BaseTool]
    attachment_tools: list[BaseTool]
    high_risk_tools: list[BaseTool]


def _group(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        return str(metadata.get("opendesign_tool_group") or metadata.get("tool_group") or "")
    return ""


def _risk(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        return str(metadata.get("risk_level") or "").lower()
    return ""


def _is_legacy_harness_tool(tool: BaseTool) -> bool:
    return any(
        predicate(tool)
        for predicate in [
            is_compact_tool,
            is_load_skill_tool,
            is_task_system_tool,
            is_task_tool,
            is_team_tool,
            is_todo_write_tool,
        ]
    )


def group_tools_for_deep_agent(tools: list[BaseTool]) -> DeepAgentToolGroups:
    coordinator: list[BaseTool] = []
    knowledge: list[BaseTool] = []
    rfem: list[BaseTool] = []
    attachments: list[BaseTool] = []
    high_risk: list[BaseTool] = []
    for tool in tools:
        if _is_legacy_harness_tool(tool):
            continue
        group = _group(tool)
        if _risk(tool) == "high":
            high_risk.append(tool)
        if group in {"dlubal_knowledge", "knowledge"}:
            knowledge.append(tool)
        elif group.startswith("rfem"):
            rfem.append(tool)
        elif group == "attachments":
            attachments.append(tool)
        else:
            coordinator.append(tool)
    return DeepAgentToolGroups(
        coordinator_tools=coordinator,
        knowledge_tools=knowledge,
        rfem_tools=rfem,
        attachment_tools=attachments,
        high_risk_tools=high_risk,
    )
