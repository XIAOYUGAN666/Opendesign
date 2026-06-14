from __future__ import annotations

from types import SimpleNamespace

from langchain_core.tools import tool

from app.agent.coordinator.hitl import (
    build_interrupt_policy,
    build_runtime_mcp_interrupt_policy,
    build_runtime_mcp_tool_policy,
)


@tool
def read_model() -> str:
    """Read model."""
    return "ok"


@tool
def write_model() -> str:
    """Write model."""
    return "ok"


def test_interrupt_policy_includes_high_risk_tools() -> None:
    read_model.metadata = {"risk_level": "read", "read_only": True}
    write_model.metadata = {"risk_level": "high", "read_only": False}

    policy = build_interrupt_policy([read_model, write_model])

    assert "write_model" in policy
    assert "read_model" not in policy
    assert policy["write_model"] == {"allowed_decisions": ["approve", "edit", "reject"]}


def test_runtime_mcp_interrupt_policy_includes_dynamic_high_risk_rfem_tools() -> None:
    service = SimpleNamespace(
        manifests={
            "rfem": SimpleNamespace(
                id="rfem",
                profiles={
                    "read_only": SimpleNamespace(
                        includes=[],
                        tools=["health_check"],
                        disabled_tools=[],
                    ),
                    "model_editing": SimpleNamespace(
                        includes=["read_only"],
                        tools=["create_nodes", "calculate_all"],
                        disabled_tools=["run_rfem_script"],
                    ),
                    "advanced_script": SimpleNamespace(
                        includes=["model_editing"],
                        tools=["run_rfem_script"],
                        disabled_tools=[],
                    ),
                },
                tools={
                    "calculate_all": {"risk_level": "high"},
                    "run_rfem_script": {"risk_level": "high", "disabled_by_default": True},
                },
            )
        },
        capabilities=lambda connector_id: {
            "tools": [
                {
                    "connector_id": connector_id,
                    "canonical_name": "mcp__rfem__health_check",
                    "risk_level": "read",
                },
                {
                    "connector_id": connector_id,
                    "canonical_name": "mcp__rfem__calculate_all",
                    "risk_level": "high",
                },
            ]
        },
    )

    policy = build_runtime_mcp_interrupt_policy(service)

    assert "mcp__rfem__calculate_all" in policy
    assert "mcp__rfem__create_nodes" in policy
    assert "mcp__rfem__run_rfem_script" in policy
    assert "mcp__rfem__health_check" not in policy


def test_runtime_mcp_policy_classifies_all_known_tools_fail_closed() -> None:
    service = SimpleNamespace(
        manifests={
            "rfem": SimpleNamespace(
                id="rfem",
                profiles={
                    "read_only": SimpleNamespace(
                        includes=[],
                        tools=["health_check"],
                        disabled_tools=[],
                    ),
                    "model_editing": SimpleNamespace(
                        includes=["read_only"],
                        tools=["create_nodes"],
                        disabled_tools=[],
                    ),
                },
                tools={"calculate_all": {"risk_level": "high"}},
            )
        },
        capabilities=lambda connector_id: {
            "tools": [
                {
                    "connector_id": connector_id,
                    "canonical_name": "mcp__rfem__cached_read",
                    "risk_level": "read",
                },
                {
                    "connector_id": connector_id,
                    "canonical_name": "mcp__rfem__cached_write",
                    "risk_level": "high",
                },
            ]
        },
    )

    policy = build_runtime_mcp_tool_policy(service)
    interrupt_on = build_runtime_mcp_interrupt_policy(service)

    assert policy.known_tool_names == frozenset(
        {
            "mcp__rfem__health_check",
            "mcp__rfem__create_nodes",
            "mcp__rfem__calculate_all",
            "mcp__rfem__cached_read",
            "mcp__rfem__cached_write",
        }
    )
    assert policy.read_only_tool_names == frozenset(
        {"mcp__rfem__health_check", "mcp__rfem__cached_read"}
    )
    assert policy.high_risk_tool_names == frozenset(
        {
            "mcp__rfem__create_nodes",
            "mcp__rfem__calculate_all",
            "mcp__rfem__cached_write",
        }
    )
    assert policy.high_risk_tool_names.issubset(interrupt_on)
