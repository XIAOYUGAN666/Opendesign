from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import AbstractSet, Any

from langchain.agents.middleware.human_in_the_loop import InterruptOnConfig

from app.agent.params.middleware.approval.types import ApprovalEvaluation
from app.agent.params.middleware.runtime_mcp import (
    RuntimeMCPRegistry,
    RuntimeMCPToolEntry,
)


class ApprovalEvaluationError(ValueError):
    """Raised before constructing official HITL when approval state is inconsistent."""


def _require_string(value: Any, *, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise ApprovalEvaluationError(f"Approval evaluation requires non-empty {field}")
    return value


def _matching_evaluations(
    tool_call: Mapping[str, Any],
    evaluations: Sequence[ApprovalEvaluation],
) -> list[ApprovalEvaluation]:
    call_id = _require_string(tool_call.get("id"), field="tool call id")
    matches = [
        evaluation
        for evaluation in evaluations
        if isinstance(evaluation, dict) and evaluation.get("tool_call_id") == call_id
    ]
    if len(matches) != 1:
        raise ApprovalEvaluationError(
            f"Expected exactly one approval evaluation for tool call {call_id!r}"
        )
    return matches


def require_matching_evaluation(
    tool_call: Mapping[str, Any],
    entry: RuntimeMCPToolEntry,
    evaluations: Sequence[ApprovalEvaluation],
) -> ApprovalEvaluation:
    evaluation = _matching_evaluations(tool_call, evaluations)[0]
    if evaluation.get("reserved_action") is not False:
        raise ApprovalEvaluationError("MCP tool evaluation cannot be a reserved action")
    if _require_string(tool_call.get("name"), field="tool call name") != entry.adapter_tool_name:
        raise ApprovalEvaluationError("MCP tool call adapter name does not match registry")
    if evaluation.get("adapter_tool_name") != entry.adapter_tool_name:
        raise ApprovalEvaluationError("Approval evaluation adapter name does not match registry")
    if evaluation.get("connector_instance_id") != entry.identity.connector_instance_id:
        raise ApprovalEvaluationError("Approval evaluation connector identity does not match")
    if evaluation.get("tool_name") != entry.identity.tool_name:
        raise ApprovalEvaluationError("Approval evaluation native tool name does not match")
    return evaluation


def require_reserved_evaluation(
    tool_call: Mapping[str, Any],
    evaluations: Sequence[ApprovalEvaluation],
) -> ApprovalEvaluation:
    evaluation = _matching_evaluations(tool_call, evaluations)[0]
    name = _require_string(tool_call.get("name"), field="tool call name")
    if evaluation.get("reserved_action") is not True:
        raise ApprovalEvaluationError("Reserved tool evaluation must be trusted and marked")
    if evaluation.get("adapter_tool_name") != name or evaluation.get("tool_name") != name:
        raise ApprovalEvaluationError("Reserved tool evaluation name does not match")
    if evaluation.get("connector_instance_id") != "":
        raise ApprovalEvaluationError("Reserved tool evaluation cannot claim a connector")
    return evaluation


def _annotations(entry: RuntimeMCPToolEntry) -> Mapping[str, Any]:
    annotations = entry.metadata.get("annotations")
    return annotations if isinstance(annotations, dict) else entry.metadata


def tool_review_description(entry: RuntimeMCPToolEntry) -> str:
    title = _annotations(entry).get("title")
    if isinstance(title, str) and title:
        return title
    return entry.native_tool_name


def reserved_tool_review_description(tool_call: Mapping[str, Any]) -> str:
    return _require_string(tool_call.get("name"), field="tool call name")


def build_batch_hitl_configs(
    *,
    tool_calls: Sequence[Mapping[str, Any]],
    evaluations: Sequence[ApprovalEvaluation],
    registry: RuntimeMCPRegistry,
    reserved_tool_names: AbstractSet[str] = frozenset(),
) -> dict[str, InterruptOnConfig]:
    """Build a fresh official HITL config for one model-produced tool-call batch."""
    configs: dict[str, InterruptOnConfig] = {}
    for tool_call in tool_calls:
        name = _require_string(tool_call.get("name"), field="tool call name")
        entry = registry.tools_by_adapter_name.get(name)
        if entry is not None:
            evaluation = require_matching_evaluation(tool_call, entry, evaluations)
            description = tool_review_description(entry)
        elif name in reserved_tool_names:
            evaluation = require_reserved_evaluation(tool_call, evaluations)
            description = reserved_tool_review_description(tool_call)
        else:
            continue

        if evaluation.get("outcome") == "human_required":
            configs[name] = {
                "allowed_decisions": ["approve", "reject"],
                "description": description,
            }
    return configs
