from __future__ import annotations

from langchain_core.tools import tool

from app.agent.deep.hitl import build_interrupt_policy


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
