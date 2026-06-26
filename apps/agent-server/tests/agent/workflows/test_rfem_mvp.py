from app.agent.workflows.rfem_mvp import (
    build_rfem_beam_candidate_action,
    preflight_rfem_beam_action,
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
