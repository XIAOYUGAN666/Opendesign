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
        }

    action_plan = [_action_plan_item(item, state.get("softwareArguments", {}))]
    if requires_approval and state.get("approvalDecision") != "approved":
        return {
            "stages": SOFTWARE_STAGES,
            "actionPlan": action_plan,
            "results": [],
            "approvalRequired": True,
            "errorClass": "approval_required",
            "finalResponse": "请求需要审批：approval_required",
        }

    executor = state["executor"]
    results = []
    for planned in action_plan:
        results.append(
            await executor.execute(
                planned["toolName"],
                planned["arguments"],
            )
        )

    return {
        "stages": SOFTWARE_STAGES,
        "actionPlan": action_plan,
        "results": results,
        "approvalRequired": requires_approval,
        "errorClass": None,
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
