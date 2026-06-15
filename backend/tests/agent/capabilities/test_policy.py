from __future__ import annotations

from langchain_core.tools import tool

from app.agent.capabilities.policy import is_high_risk_tool, is_read_only_tool


@tool
def read_model() -> str:
    """Read the current model."""

    return "model"


@tool
def mutate_model() -> str:
    """Mutate the current model."""

    return "mutated"


def test_policy_uses_read_only_and_risk_metadata(monkeypatch):
    monkeypatch.setattr(
        read_model,
        "metadata",
        {"read_only": True, "risk_level": "read"},
    )
    monkeypatch.setattr(
        mutate_model,
        "metadata",
        {"read_only": False, "risk_level": "high"},
    )

    assert is_read_only_tool(read_model) is True
    assert is_high_risk_tool(read_model) is False
    assert is_read_only_tool(mutate_model) is False
    assert is_high_risk_tool(mutate_model) is True
