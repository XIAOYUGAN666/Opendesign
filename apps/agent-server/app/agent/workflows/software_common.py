from __future__ import annotations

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
) -> dict[str, Any]:
    inventory: ToolInventory = state["inventory"]
    item = _select_item(inventory, action)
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
        return {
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

    executor = state["executor"]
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
        "approvalRequired": requires_approval,
        "errorClass": None,
        "toolCallCounts": tool_call_counts,
        "toolEvents": tool_events,
        "finalInterruptPolicy": {"required": False},
        "finalResponse": "软件工作流执行完成。",
    }


def _select_item(inventory: ToolInventory, action: str) -> ToolInventoryItem | None:
    for item in inventory.items:
        if item.action == action:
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
