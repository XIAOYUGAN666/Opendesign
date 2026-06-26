from __future__ import annotations

from typing import Any


RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server"
REQUIRED_CREATE_TOOLS = {
    "dlubal_rfem_create_model",
    "dlubal_rfem_create_object_list",
    "dlubal_rfem_get_object",
}
ORDERED_CREATE_TOOLS = [
    "dlubal_rfem_create_model",
    "dlubal_rfem_create_object_list",
    "dlubal_rfem_get_object",
]


def is_rfem_beam_create_intent(intent: dict[str, Any] | None) -> bool:
    return isinstance(intent, dict) and (
        intent.get("operation") == "create"
        and intent.get("targetSystem") == "rfem"
        and intent.get("targetObject") == "steel_i_beam"
    )


def build_rfem_beam_candidate_action(intent: dict[str, Any]) -> dict[str, Any]:
    length = _length(intent)
    return {
        "id": "rfem-create-1m-steel-i-beam",
        "type": "execute_tool",
        "title": f"在 RFEM 中创建 {length:g} m 工字钢梁",
        "description": "创建一个最小 RFEM 初始模型，包含两个节点和一根钢制工字钢梁。",
        "requiredContext": ["rfem_tool_schema", "rfem_provider_state"],
        "missingContext": [],
        "assumptions": [
            "起点为 (0, 0, 0)",
            f"终点为 ({length:g}, 0, 0)",
            "材料采用 RFEM 可用默认钢材",
            "截面采用 RFEM 可用默认 I/H 型钢截面",
            "未添加荷载",
            "未添加支座",
            "未执行计算",
            "未导出报告",
        ],
        "tools": ORDERED_CREATE_TOOLS,
        "sideEffect": True,
        "riskTags": ["write", "external_effect"],
        "riskLevel": "medium",
        "approvalRequired": "depends_on_approval_mode",
        "expectedOutcome": "RFEM 中存在一个 1 m 工字钢梁初始模型。",
        "parameters": {"lengthMeters": length},
    }


def preflight_rfem_beam_action(
    state: dict[str, Any],
    action: dict[str, Any],
) -> dict[str, Any]:
    checks: list[dict[str, str]] = []
    blocking: list[dict[str, str]] = []
    length = float(action.get("parameters", {}).get("lengthMeters", 1.0))

    provider_running = _provider_running(state)
    _record(
        checks,
        blocking,
        name="provider_connection",
        passed=provider_running,
        message="RFEM provider is running."
        if provider_running
        else "RFEM provider is not running.",
    )

    visible_tools = set(state.get("visibleToolNames", []))
    missing_tools = sorted(REQUIRED_CREATE_TOOLS - visible_tools)
    _record(
        checks,
        blocking,
        name="tool_availability",
        passed=not missing_tools,
        message="Required RFEM tools are visible."
        if not missing_tools
        else f"Missing RFEM tools: {', '.join(missing_tools)}",
    )

    _record(
        checks,
        blocking,
        name="length_parse",
        passed=length > 0,
        message=f"Beam length parsed as {length:g} m.",
    )

    return {
        "status": "fail" if blocking else "pass",
        "checks": checks,
        "normalizedArgs": {
            "lengthMeters": length,
            "start": [0, 0, 0],
            "end": [length, 0, 0],
            "material": "default_steel",
            "section": "default_i_or_h_section",
        },
        "detectedRisks": ["write", "external_effect"],
        "recoveryRequired": "if_available",
        "recoveryAttempted": False,
        "recoveryReason": "MVP recovery point is traced but not implemented.",
        "blockingFailures": blocking,
        "warnings": [],
    }


def evaluate_rfem_policy(
    *,
    approval_mode: str,
    preflight_result: dict[str, Any],
    action: dict[str, Any],
) -> dict[str, Any]:
    if preflight_result.get("status") == "fail":
        return {
            "status": "deny",
            "decisionSource": "system",
            "riskReasons": ["preflight failed; side-effect execution is blocked"],
            "allowedDecisions": [],
            "recoveryRequired": "if_available",
            "traceOnlyReview": False,
        }
    if approval_mode == "full_access":
        return {
            "status": "allow",
            "decisionSource": "full_access",
            "riskReasons": ["full_access allows side-effect execution after preflight"],
            "allowedDecisions": [],
            "recoveryRequired": "if_available",
            "traceOnlyReview": True,
        }
    if approval_mode == "auto_approve":
        return {
            "status": "allow",
            "decisionSource": "auto_reviewer",
            "riskReasons": ["auto_approve allowed clean RFEM create action"],
            "allowedDecisions": [],
            "recoveryRequired": "if_available",
            "traceOnlyReview": False,
        }
    return {
        "status": "interrupt",
        "decisionSource": "human_required",
        "riskReasons": ["request_approval requires approval for RFEM write action"],
        "allowedDecisions": ["approve", "edit", "reject"],
        "recoveryRequired": "if_available",
        "traceOnlyReview": False,
    }


async def run_rfem_beam_execution(
    executor: Any,
    action: dict[str, Any],
    preflight_result: dict[str, Any],
) -> dict[str, Any]:
    args = preflight_result["normalizedArgs"]
    model_result = await executor.execute(
        "dlubal_rfem_create_model",
        {"model_name": "opendesign_1m_i_beam"},
    )
    create_result = await executor.execute(
        "dlubal_rfem_create_object_list",
        {
            "object_data_list": [
                {
                    "pathname": "structure_core/node",
                    "request": {
                        "no": 1,
                        "coordinate_1": 0,
                        "coordinate_2": 0,
                        "coordinate_3": 0,
                    },
                },
                {
                    "pathname": "structure_core/node",
                    "request": {
                        "no": 2,
                        "coordinate_1": args["end"][0],
                        "coordinate_2": 0,
                        "coordinate_3": 0,
                    },
                },
                {
                    "pathname": "structure_core/member",
                    "request": {"no": 1, "node_start": 1, "node_end": 2},
                },
            ]
        },
    )
    member = await executor.execute(
        "dlubal_rfem_get_object",
        {"no": 1, "pathname": "structure_core/member"},
    )
    return {
        "results": [model_result, create_result, member],
        "verification": {
            "memberExists": bool(member),
            "lengthMeters": args["lengthMeters"],
            "materialAssigned": bool(member.get("material"))
            if isinstance(member, dict)
            else False,
            "sectionAssigned": bool(member.get("section"))
            if isinstance(member, dict)
            else False,
        },
    }


def _length(intent: dict[str, Any]) -> float:
    parameters = intent.get("parameters")
    if isinstance(parameters, dict):
        value = parameters.get("lengthMeters")
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    return 1.0


def _provider_running(state: dict[str, Any]) -> bool:
    runtime = state.get("toolRuntimeState")
    providers = getattr(runtime, "providers", None)
    if providers is None and isinstance(runtime, dict):
        providers = runtime.get("providers", [])
    for provider in providers or []:
        provider_id = getattr(provider, "providerId", None)
        status = getattr(provider, "status", None)
        if isinstance(provider, dict):
            provider_id = provider.get("providerId")
            status = provider.get("status")
        if provider_id == RFEM_PROVIDER_ID and status == "running":
            return True
    return False


def _record(
    checks: list[dict[str, str]],
    blocking: list[dict[str, str]],
    *,
    name: str,
    passed: bool,
    message: str,
) -> None:
    item = {"name": name, "status": "pass" if passed else "fail", "message": message}
    checks.append(item)
    if not passed:
        blocking.append(item)
