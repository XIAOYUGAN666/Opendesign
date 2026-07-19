from __future__ import annotations

import pytest
from langchain_core.tools import tool

from app.agent.params.middleware.approval.hitl import (
    ApprovalEvaluationError,
    build_batch_hitl_configs,
)
from app.agent.params.middleware.approval.types import ApprovalEvaluation, ToolIdentity
from app.agent.params.middleware.runtime_mcp import RuntimeMCPRegistry, RuntimeMCPToolEntry


CONNECTOR_ID = "ci_0123456789abcdef0123456789abcdef"
ADAPTER_NAME = f"{CONNECTOR_ID}_run_rfem_script"


@tool
def run_rfem_script(code: str) -> str:
    """Run RFEM script."""
    return code


def make_registry() -> RuntimeMCPRegistry:
    return RuntimeMCPRegistry(
        tools_by_adapter_name={
            ADAPTER_NAME: RuntimeMCPToolEntry(
                identity=ToolIdentity(CONNECTOR_ID, "run_rfem_script"),
                adapter_tool_name=ADAPTER_NAME,
                native_tool_name="run_rfem_script",
                connector_instance_id=CONNECTOR_ID,
                transport="http",
                url="http://127.0.0.1:8765/mcp",
                tool=run_rfem_script.model_copy(update={"name": ADAPTER_NAME}),
                metadata={"annotations": {"title": "Run RFEM script"}},
                risk="destructive",
            )
        }
    )


def call(call_id: str, name: str = ADAPTER_NAME) -> dict:
    return {"id": call_id, "name": name, "args": {"code": "print(1)"}, "type": "tool_call"}


def evaluation(call_id: str, outcome: str = "human_required") -> ApprovalEvaluation:
    return {
        "tool_call_id": call_id,
        "connector_instance_id": CONNECTOR_ID,
        "tool_name": "run_rfem_script",
        "adapter_tool_name": ADAPTER_NAME,
        "mode": "manual",
        "outcome": outcome,
        "source": "mode",
        "risk": "destructive",
        "risk_codes": ["NONE"],
        "reason": "fixture",
        "reserved_action": False,
    }


def test_build_batch_hitl_configs_selects_only_human_required_calls() -> None:
    configs = build_batch_hitl_configs(
        tool_calls=[call("human"), call("auto"), call("blocked")],
        evaluations=[
            evaluation("human"),
            evaluation("auto", "auto_allow"),
            evaluation("blocked", "blocked"),
        ],
        registry=make_registry(),
    )

    assert list(configs) == [ADAPTER_NAME]
    assert configs[ADAPTER_NAME]["allowed_decisions"] == ["approve", "reject"]
    assert "Run RFEM script" in configs[ADAPTER_NAME]["description"]


@pytest.mark.parametrize(
    "evaluations",
    [
        [],
        [evaluation("call-1"), evaluation("call-1")],
        [{**evaluation("call-1"), "tool_name": "wrong_tool"}],
        [{**evaluation("call-1"), "adapter_tool_name": "wrong_name"}],
        [{**evaluation("call-1"), "connector_instance_id": "ci_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}],
    ],
)
def test_build_batch_hitl_configs_fails_closed_on_bad_external_evaluation(evaluations: list) -> None:
    with pytest.raises(ApprovalEvaluationError):
        build_batch_hitl_configs(
            tool_calls=[call("call-1")], evaluations=evaluations, registry=make_registry()
        )


def test_reserved_tool_requires_trusted_reserved_evaluation() -> None:
    reserved_call = call("reserved", "desktop_export")
    reserved_evaluation = {
        **evaluation("reserved"),
        "connector_instance_id": "",
        "tool_name": "desktop_export",
        "adapter_tool_name": "desktop_export",
        "reserved_action": True,
    }

    configs = build_batch_hitl_configs(
        tool_calls=[reserved_call],
        evaluations=[reserved_evaluation],
        registry=make_registry(),
        reserved_tool_names={"desktop_export"},
    )

    assert configs["desktop_export"]["allowed_decisions"] == ["approve", "reject"]


def test_unknown_tool_is_ignored_and_no_unsupported_decisions_are_emitted() -> None:
    configs = build_batch_hitl_configs(
        tool_calls=[call("unknown", "native_tool")],
        evaluations=[],
        registry=make_registry(),
    )

    assert configs == {}
    assert all("edit" not in config["allowed_decisions"] for config in configs.values())
    assert all("respond" not in config["allowed_decisions"] for config in configs.values())
