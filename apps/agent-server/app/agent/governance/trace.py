from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.agent.governance.state import GovernanceState
from app.agent.policy.models import HarnessPolicy

TRACE_VERSION = 1


def build_trace_contract(state: GovernanceState | dict[str, Any]) -> dict[str, Any]:
    policy = state.get("policy")
    runtime_context = _runtime_context(state.get("runtimeContext"))
    task_class = str(state.get("taskClass") or "unknown")
    required_capabilities = [
        _dump_model(item) for item in state.get("requiredCapabilities", [])
    ]
    return {
        "version": TRACE_VERSION,
        "thread_id": str(
            runtime_context.get("threadId") or state.get("threadId") or "unknown-thread"
        ),
        "run_id": str(state.get("runId") or "unknown-run"),
        "runtime_context": runtime_context,
        "task_class": task_class,
        "classification_reason": str(
            state.get("classificationReason") or "classification reason unavailable"
        ),
        "required_capabilities": required_capabilities,
        "capability_resolution_reason": _capability_resolution_reason(
            required_capabilities
        ),
        "policy_id": str(state.get("policyId") or f"harness:{task_class}"),
        "policy_version": state.get("policyVersion") or 1,
        "route": _policy_route(policy, state.get("route")),
        "workflow_profile": state.get("workflowProfile"),
        "workflow_selection_reason": str(
            state.get("workflowSelectionReason") or "workflow selection reason unavailable"
        ),
        "visible_tools": list(state.get("visibleToolNames", [])),
        "hidden_tools_with_reasons": list(state.get("hiddenToolsWithReasons", [])),
        "tool_call_counts": dict(state.get("toolCallCounts", {})),
        "tool_events": list(state.get("toolEvents", [])),
        "final_interrupt_policy": state.get("finalInterruptPolicy"),
        "interrupt_decisions": list(state.get("interruptDecisions", [])),
        "approval_events": list(state.get("approvalEvents", [])),
        "retrieved_sources": list(state.get("retrievedSources", [])),
        "error_class": state.get("errorClass"),
        "provider_runtime_revision": int(state.get("providerRuntimeRevision", 0)),
        "normalized_intent": _dict_value(state.get("normalizedIntent")),
        "task_depth": state.get("taskDepth"),
        "context_inventory": _dict_value(state.get("contextInventory")),
        "candidate_actions": list(state.get("candidateActions", [])),
        "selected_action": _dict_value(state.get("selectedAction")),
        "preflight_result": _dict_value(state.get("preflightResult")),
        "risk_assessment": _dict_value(state.get("riskAssessment")),
        "policy_decision": _dict_value(state.get("policyDecision")),
        "approval_request": _dict_value(state.get("approvalRequest")),
        "approval_decision": _dict_value(state.get("approvalDecision")),
        "final_response_present": bool(state.get("finalResponse")),
    }


def _runtime_context(value: object) -> dict[str, Any]:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return dict(value)
    return {}


def _dump_model(value: object) -> dict[str, Any]:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return dict(value)
    return {"value": str(value)}


def _dict_value(value: object) -> dict[str, Any]:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return dict(value)
    return {}


def _policy_route(policy: object, selected_route: object) -> str:
    if isinstance(policy, HarnessPolicy):
        return policy.routePolicy.route
    route = selected_route if isinstance(selected_route, str) else "ask_user"
    if route in {"deterministic", "deep_agent", "workflow_or_deep_agent", "ask_user"}:
        return route
    return "deterministic"


def _capability_resolution_reason(required_capabilities: list[dict[str, Any]]) -> str:
    if not required_capabilities:
        return "No external capability required by classifier."
    domains = ", ".join(
        sorted(
            {
                str(item.get("domain"))
                for item in required_capabilities
                if item.get("domain")
            }
        )
    )
    return f"Required capabilities derived from task class: {domains}."
