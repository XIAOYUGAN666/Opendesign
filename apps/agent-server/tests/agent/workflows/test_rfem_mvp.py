import pytest

from app.agent.workflows.rfem_mvp import (
    build_rfem_beam_candidate_action,
    evaluate_rfem_policy,
    preflight_rfem_beam_action,
    run_rfem_beam_execution,
)


def test_build_rfem_beam_candidate_action_uses_default_assumptions() -> None:
    action = build_rfem_beam_candidate_action(
        {
            "operation": "create",
            "targetSystem": "rfem",
            "targetObject": "steel_i_beam",
            "parameters": {"lengthMeters": 1.0},
        }
    )

    assert action["type"] == "execute_tool"
    assert action["title"] == "在 RFEM 中创建 1 m 工字钢梁"
    assert action["sideEffect"] is True
    assert action["riskTags"] == ["write", "external_effect"]
    assert "未添加荷载" in action["assumptions"]


def test_preflight_passes_when_rfem_context_is_ready() -> None:
    state = {
        "toolRuntimeState": {
            "providers": [
                {"providerId": "dlubal-rfem-mcp_server", "status": "running"}
            ]
        },
        "visibleToolNames": [
            "dlubal_rfem_create_model",
            "dlubal_rfem_create_object_list",
            "dlubal_rfem_get_object",
        ],
    }
    action = build_rfem_beam_candidate_action({"parameters": {"lengthMeters": 1.0}})

    result = preflight_rfem_beam_action(state, action)

    assert result["status"] == "pass"
    assert result["normalizedArgs"]["lengthMeters"] == 1.0
    assert result["recoveryRequired"] == "if_available"


def test_preflight_fails_when_rfem_provider_is_not_running() -> None:
    action = build_rfem_beam_candidate_action({"parameters": {"lengthMeters": 1.0}})

    result = preflight_rfem_beam_action(
        {"toolRuntimeState": {"providers": []}, "visibleToolNames": []},
        action,
    )

    assert result["status"] == "fail"
    assert result["blockingFailures"][0]["name"] == "provider_connection"


def test_request_approval_interrupts_side_effect_action() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="request_approval",
        preflight_result={"status": "pass", "warnings": []},
        action={"riskTags": ["write", "external_effect"], "riskLevel": "medium"},
    )

    assert decision["status"] == "interrupt"
    assert decision["decisionSource"] == "human_required"
    assert decision["allowedDecisions"] == ["approve", "edit", "reject"]


def test_auto_approve_allows_clean_preflight() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="auto_approve",
        preflight_result={"status": "pass", "warnings": []},
        action={"riskTags": ["write", "external_effect"], "riskLevel": "medium"},
    )

    assert decision["status"] == "allow"
    assert decision["decisionSource"] == "auto_reviewer"


def test_full_access_allows_with_trace_only_review() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="full_access",
        preflight_result={"status": "pass", "warnings": []},
        action={"riskTags": ["write", "external_effect"], "riskLevel": "medium"},
    )

    assert decision["status"] == "allow"
    assert decision["decisionSource"] == "full_access"
    assert decision["traceOnlyReview"] is True


def test_preflight_failure_denies_execution() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="full_access",
        preflight_result={
            "status": "fail",
            "blockingFailures": [{"name": "provider_connection"}],
        },
        action={"riskTags": ["write"], "riskLevel": "medium"},
    )

    assert decision["status"] == "deny"
    assert "preflight failed" in decision["riskReasons"][0]


class FakeExecutor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def execute(
        self,
        tool_name: str,
        arguments: dict[str, object],
    ) -> dict[str, object]:
        self.calls.append((tool_name, arguments))
        if tool_name == "dlubal_rfem_get_object":
            return {"no": 1, "length": 1.0, "material": "S235", "section": "IPE 100"}
        return {"status": "complete", "tool": tool_name}


@pytest.mark.asyncio
async def test_run_rfem_beam_execution_calls_ordered_tools_and_verifies() -> None:
    executor = FakeExecutor()
    action = build_rfem_beam_candidate_action({"parameters": {"lengthMeters": 1.0}})
    preflight = preflight_rfem_beam_action(
        {
            "toolRuntimeState": {
                "providers": [
                    {"providerId": "dlubal-rfem-mcp_server", "status": "running"}
                ]
            },
            "visibleToolNames": [
                "dlubal_rfem_create_model",
                "dlubal_rfem_create_object_list",
                "dlubal_rfem_get_object",
            ],
        },
        action,
    )

    result = await run_rfem_beam_execution(executor, action, preflight)

    assert [name for name, _ in executor.calls] == [
        "dlubal_rfem_create_model",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_get_object",
    ]
    assert result["verification"]["memberExists"] is True
    assert result["verification"]["lengthMeters"] == 1.0
