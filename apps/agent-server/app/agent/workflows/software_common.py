from __future__ import annotations

from typing import Any

from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.workflows.rfem_mvp import (
    build_rfem_beam_candidate_action,
    evaluate_rfem_policy,
    is_rfem_beam_create_intent,
    preflight_rfem_beam_action,
    run_rfem_beam_execution,
)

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
    intent = state.get("normalizedIntent")
    if action == "create" and is_rfem_beam_create_intent(intent):
        candidate = build_rfem_beam_candidate_action(intent)
        preflight = preflight_rfem_beam_action(state, candidate)
        policy_decision = evaluate_rfem_policy(
            approval_mode=_approval_mode(state),
            preflight_result=preflight,
            action=candidate,
        )
        if policy_decision["status"] == "deny":
            return {
                "candidateActions": [candidate],
                "selectedAction": candidate,
                "preflightResult": preflight,
                "policyDecision": policy_decision,
                "errorClass": "preflight_failed",
                "finalResponse": "请求未执行：RFEM preflight 未通过。",
                "toolCallCounts": {},
                "toolEvents": [],
            }
        approval_decision = _approval_decision(state)
        if approval_decision["type"] == "reject":
            return {
                "candidateActions": [candidate],
                "selectedAction": candidate,
                "preflightResult": preflight,
                "policyDecision": policy_decision,
                "approvalDecision": approval_decision,
                "approvalRequired": False,
                "errorClass": "approval_rejected",
                "results": [],
                "toolCallCounts": {},
                "toolEvents": [],
                "finalInterruptPolicy": {"required": False},
                "finalResponse": "已取消本次 RFEM 建模，没有执行工具调用。",
            }
        approved_for_execution = approval_decision["type"] in {"approve", "edit"}
        if policy_decision["status"] == "interrupt" and not approved_for_execution:
            return _rfem_approval_required_update(candidate, preflight, policy_decision)

        execution = await run_rfem_beam_execution(state["executor"], candidate, preflight)
        return {
            "candidateActions": [candidate],
            "selectedAction": candidate,
            "preflightResult": preflight,
            "policyDecision": policy_decision,
            "results": execution["results"],
            "verification": execution["verification"],
            "approvalRequired": False,
            "errorClass": None,
            "toolCallCounts": {
                "dlubal_rfem_create_model": 1,
                "dlubal_rfem_create_object_list": 1,
                "dlubal_rfem_get_object": 1,
            },
            "toolEvents": [
                {
                    "tool_name": "dlubal_rfem_create_object_list",
                    "provider_id": "dlubal-rfem-mcp_server",
                    "action": "create",
                    "risks": ["write", "external_effect"],
                    "outcome": "success",
                    "reason": "rfem beam created",
                    "error_class": None,
                }
            ],
            "finalInterruptPolicy": {"required": False},
            "finalResponse": _rfem_success_response(candidate, execution["verification"]),
        }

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


def _approval_mode(state: dict[str, Any]) -> str:
    runtime_context = state.get("runtimeContext")
    if isinstance(runtime_context, dict):
        value = runtime_context.get("approvalModeSnapshot")
    else:
        value = getattr(runtime_context, "approvalModeSnapshot", None)
    if value in {"request_approval", "auto_approve", "full_access"}:
        return str(value)
    return "request_approval"


def _approval_decision(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("approvalDecision") == "approved":
        return {"type": "approve"}
    decisions = state.get("interruptDecisions") or []
    if isinstance(decisions, list) and decisions:
        decision = decisions[0]
        if isinstance(decision, dict):
            return decision
    return {"type": "pending"}


def _rfem_approval_required_update(
    candidate: dict[str, Any],
    preflight: dict[str, Any],
    policy_decision: dict[str, Any],
) -> dict[str, Any]:
    return {
        "candidateActions": [candidate],
        "selectedAction": candidate,
        "preflightResult": preflight,
        "policyDecision": policy_decision,
        "approvalRequired": True,
        "errorClass": "approval_required",
        "approvalRequest": {
            "interruptId": "pending",
            "actionRequests": [
                {
                    "id": candidate["id"],
                    "title": candidate["title"],
                    "toolName": "dlubal_rfem_create_object_list",
                    "argsSummary": "创建两个节点和一根 1 m 工字钢梁。",
                    "args": preflight["normalizedArgs"],
                    "assumptions": candidate["assumptions"],
                    "riskTags": candidate["riskTags"],
                    "riskLevel": candidate["riskLevel"],
                    "allowedDecisions": policy_decision["allowedDecisions"],
                }
            ],
        },
        "approvalEvents": [
            {
                "interrupt_id": "pending",
                "tool_name": "dlubal_rfem_create_object_list",
                "required": True,
                "reason": policy_decision["riskReasons"][0],
                "decision": None,
            }
        ],
        "finalInterruptPolicy": {
            "required": True,
            "allowedDecisions": policy_decision["allowedDecisions"],
            "reason": policy_decision["riskReasons"][0],
        },
        "toolCallCounts": {},
        "toolEvents": [
            {
                "tool_name": "dlubal_rfem_create_object_list",
                "provider_id": "dlubal-rfem-mcp_server",
                "action": "create",
                "risks": ["write", "external_effect"],
                "outcome": "interrupted",
                "reason": "approval_required",
                "error_class": "approval_required",
            }
        ],
        "finalResponse": "请求需要审批：approval_required",
    }


def _rfem_success_response(
    candidate: dict[str, Any],
    verification: dict[str, Any],
) -> str:
    assumptions = "；".join(candidate.get("assumptions", []))
    length = verification.get("lengthMeters", 1.0)
    return (
        f"已在 RFEM 中创建一个 {length:g} m 长的工字钢梁初始模型。"
        f"采用默认假设：{assumptions}。"
        "本次未添加荷载、支座、计算工况或导出报告。"
    )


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
