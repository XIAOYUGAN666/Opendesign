from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.agent.tools.inventory import ToolInventory, ToolInventoryItem

SOFTWARE_STAGES = [
    "resolve_provider",
    "inspect_state",
    "build_action_plan",
    "approval_gate",
    "execute_actions",
    "verify_result",
    "synthesize_response",
]


async def run_software_workflow(
    state: dict,
    *,
    action: str,
    requires_approval: bool,
    interrupt_func: Callable[[dict[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    inventory: ToolInventory = state["inventory"]
    item = _select_item(inventory, action, state.get("visibleToolNames"))
    if item is None:
        return {
            "stages": SOFTWARE_STAGES,
            "actionPlan": [],
            "results": [],
            "approvalRequired": requires_approval,
            "errorClass": "capability_unavailable",
            "finalResponse": "请求未执行：capability_unavailable",
            "toolCallCounts": {},
        }

    action_plan = [_action_plan_item(item, state.get("softwareArguments", {}))]
    if requires_approval and state.get("approvalDecision") != "approved":
        approval_update = {
            "stages": SOFTWARE_STAGES,
            "actionPlan": action_plan,
            "results": [],
            "approvalRequired": True,
            "errorClass": "approval_required",
            "finalInterruptPolicy": {
                "required": True,
                "allowedDecisions": ["approve", "edit", "reject", "respond"],
                "reason": "Harness policy requires approval for software write action.",
            },
            "approvalEvents": [
                {
                    "interrupt_id": "pending",
                    "tool_name": item.name,
                    "required": True,
                    "reason": "software write requires approval",
                    "decision": None,
                }
            ],
            "toolCallCounts": {},
            "toolEvents": [
                {
                    "tool_name": item.name,
                    "capability_id": item.capabilityId,
                    "provider_id": item.providerId,
                    "action": item.action,
                    "risks": item.risks,
                    "outcome": "interrupted",
                    "reason": "approval_required",
                    "error_class": "approval_required",
                }
            ],
            "finalResponse": "请求需要审批：approval_required",
        }
        if interrupt_func is None:
            return approval_update
        approval_decision = _decision_from_resume(
            interrupt_func(_generic_interrupt_payload(state, action_plan[0], item))
        )
        if approval_decision["type"] not in {"approve", "edit", "reject", "respond"}:
            return _invalid_resume_update()
        if approval_decision["type"] == "reject":
            return _generic_rejected_update(action_plan, item, approval_decision)
        if approval_decision["type"] == "respond":
            return _generic_responded_update(action_plan, item, approval_decision)
        if approval_decision["type"] == "edit":
            edited_action = approval_decision.get("edited_action") or approval_decision.get(
                "editedAction"
            )
            if not isinstance(edited_action, dict) or edited_action.get("name") != item.name:
                return _invalid_resume_update("Edited tool name changed.")
            edited_args = edited_action.get("args")
            if not isinstance(edited_args, dict):
                return _invalid_resume_update("Edited args must be an object.")
            action_plan = [{**action_plan[0], "arguments": edited_args}]

    executor = state.get("executor")
    if executor is None:
        return _missing_executor_update()
    results = []
    tool_call_counts: dict[str, int] = {}
    tool_events: list[dict[str, Any]] = []
    for planned in action_plan:
        tool_name = planned["toolName"]
        try:
            results.append(
                await executor.execute(
                    tool_name,
                    planned["arguments"],
                )
            )
        except Exception as exc:
            tool_call_counts[tool_name] = tool_call_counts.get(tool_name, 0) + 1
            tool_events.append(_tool_event(planned, "error", str(exc), "unexpected_error"))
            return {
                "stages": SOFTWARE_STAGES,
                "actionPlan": action_plan,
                "results": results,
                "approvalRequired": requires_approval,
                "errorClass": "unexpected_error",
                "toolCallCounts": tool_call_counts,
                "toolEvents": tool_events,
                "finalResponse": "软件工作流执行失败：unexpected_error",
            }
        tool_call_counts[tool_name] = tool_call_counts.get(tool_name, 0) + 1
        tool_events.append(_tool_event(planned, "success", "software workflow tool executed", None))

    return {
        "stages": SOFTWARE_STAGES,
        "actionPlan": action_plan,
        "results": results,
        "approvalRequired": False,
        "errorClass": None,
        "toolCallCounts": tool_call_counts,
        "toolEvents": tool_events,
        "finalInterruptPolicy": {"required": False},
        "finalResponse": "软件工作流执行完成。",
    }


def _generic_interrupt_payload(
    state: dict[str, Any],
    planned: dict[str, Any],
    item: ToolInventoryItem,
) -> dict[str, Any]:
    return {
        "version": 1,
        "interruptId": f"approval-{item.name}",
        "threadId": str(state.get("threadId") or "unknown-thread"),
        "runId": str(state.get("runId") or "unknown-run"),
        "toolCallId": item.name,
        "toolName": item.name,
        "capabilityId": item.capabilityId,
        "providerId": item.providerId,
        "action": item.action,
        "risks": item.risks,
        "policyId": str(state.get("policyId") or item.capabilityId),
        "policyVersion": state.get("policyVersion") or 1,
        "allowedDecisions": ["approve", "edit", "reject", "respond"],
        "requireReason": "Harness policy requires approval for software write action.",
        "arguments": planned["arguments"],
        "runtimeRevision": _runtime_revision(state),
        "display": {
            "title": f"Approve {item.name}",
            "description": "Review tool arguments before execution.",
        },
    }


def _decision_from_resume(resume: Any) -> dict[str, Any]:
    if isinstance(resume, dict) and isinstance(resume.get("decisions"), list):
        decision = dict(resume["decisions"][0]) if resume["decisions"] else {}
        if isinstance(resume.get("runtimeRevision"), int):
            decision["_runtimeRevision"] = resume["runtimeRevision"]
        return decision
    return dict(resume) if isinstance(resume, dict) else {}


def _runtime_revision(state: dict[str, Any]) -> int:
    revision = state.get("providerRuntimeRevision")
    if isinstance(revision, int) and revision >= 0:
        return revision
    runtime = state.get("toolRuntimeState")
    runtime_revision = getattr(runtime, "revision", None)
    if isinstance(runtime_revision, int) and runtime_revision >= 0:
        return runtime_revision
    if isinstance(runtime, dict) and isinstance(runtime.get("revision"), int):
        return int(runtime["revision"])
    return 0


def _generic_rejected_update(
    action_plan: list[dict[str, Any]],
    item: ToolInventoryItem,
    decision: dict[str, Any],
) -> dict[str, Any]:
    return {
        "stages": SOFTWARE_STAGES,
        "actionPlan": action_plan,
        "approvalDecision": decision,
        "approvalRequired": False,
        "errorClass": "approval_rejected",
        "results": [],
        "toolCallCounts": {},
        "toolEvents": [
            _tool_event(
                action_plan[0],
                "interrupted",
                "approval_rejected",
                "approval_rejected",
            )
        ],
        "finalInterruptPolicy": {"required": False},
        "finalResponse": f"已取消工具调用：{item.name}",
    }


def _generic_responded_update(
    action_plan: list[dict[str, Any]],
    item: ToolInventoryItem,
    decision: dict[str, Any],
) -> dict[str, Any]:
    response = str(decision.get("response") or "")
    return {
        "stages": SOFTWARE_STAGES,
        "actionPlan": action_plan,
        "approvalDecision": decision,
        "approvalRequired": False,
        "errorClass": None,
        "results": [],
        "toolCallCounts": {},
        "toolEvents": [
            _tool_event(action_plan[0], "interrupted", "human_response", None)
        ],
        "finalInterruptPolicy": {"required": False},
        "finalResponse": response or f"已跳过工具调用：{item.name}",
    }


def _invalid_resume_update(message: str = "Unsupported decision.") -> dict[str, Any]:
    return {
        "approvalRequired": False,
        "errorClass": "invalid_resume",
        "results": [],
        "toolCallCounts": {},
        "toolEvents": [],
        "finalInterruptPolicy": {"required": False},
        "finalResponse": f"审批决定无效：{message}",
    }


def _missing_executor_update() -> dict[str, Any]:
    return {
        "approvalRequired": False,
        "errorClass": "missing_executor",
        "results": [],
        "toolCallCounts": {},
        "toolEvents": [],
        "finalInterruptPolicy": {"required": False},
        "finalResponse": "请求未执行：missing_executor",
    }


def _select_item(
    inventory: ToolInventory,
    action: str,
    visible_tool_names: object = None,
) -> ToolInventoryItem | None:
    visible = set(visible_tool_names) if isinstance(visible_tool_names, list) else None
    for item in inventory.items:
        if item.action == action and (visible is None or item.name in visible):
            return item
    return None


def _action_plan_item(
    item: ToolInventoryItem,
    arguments: object,
) -> dict[str, Any]:
    return {
        "toolName": item.name,
        "capabilityId": item.capabilityId,
        "providerId": item.providerId,
        "action": item.action,
        "risks": item.risks,
        "arguments": arguments if isinstance(arguments, dict) else {},
    }


def _tool_event(
    planned: dict[str, Any],
    outcome: str,
    reason: str,
    error_class: str | None,
) -> dict[str, Any]:
    return {
        "tool_name": planned["toolName"],
        "capability_id": planned["capabilityId"],
        "provider_id": planned["providerId"],
        "action": planned["action"],
        "risks": planned["risks"],
        "outcome": outcome,
        "reason": reason,
        "error_class": error_class,
    }
