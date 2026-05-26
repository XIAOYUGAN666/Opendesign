from __future__ import annotations

from langchain_core.tools import StructuredTool

from app.agent.tool_policy import classify_tool_risk, is_rfem_tool, wrap_rfem_tool_for_approval


def test_tool_policy_classifies_read_tools_as_low_risk():
    tool = StructuredTool.from_function(
        func=lambda object_id: f"object {object_id}",
        name="rfem_get_member",
        description="Read RFEM member data",
    )

    policy = classify_tool_risk(tool)

    assert is_rfem_tool(tool)
    assert policy.risk_level == "read"
    assert policy.requires_confirmation is False


def test_tool_policy_classifies_model_changes_as_high_risk():
    tool = StructuredTool.from_function(
        func=lambda member_id, force: "load applied",
        name="rfem_create_member_load",
        description="Create or modify loads in RFEM",
    )

    policy = classify_tool_risk(tool)

    assert policy.risk_level == "high"
    assert policy.requires_confirmation is True


def test_wrap_rfem_tool_keeps_read_tools_unwrapped():
    tool = StructuredTool.from_function(
        func=lambda object_id: f"object {object_id}",
        name="rfem_get_member",
        description="Read RFEM member data",
    )

    wrapped = wrap_rfem_tool_for_approval(tool)

    assert wrapped is tool
