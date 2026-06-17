from app.agent.permissions import build_interrupt_policy
from app.tool_registry.schema import ToolSnapshot


def make_tool(name: str, risk: str, required: bool) -> ToolSnapshot:
    return ToolSnapshot.model_validate(
        {
            "name": name,
            "provider": "dlubal-rfem",
            "kind": "mcp",
            "risk": risk,
            "enabled": True,
            "description": name,
            "interrupt": {
                "required": required,
                "allowedDecisions": ["approve", "reject"] if required else [],
                "description": f"{name} policy",
            },
        }
    )


def test_build_interrupt_policy_includes_dangerous_tools() -> None:
    tools = [
        make_tool("dlubal_rfem.get_active_model_info", "read", False),
        make_tool("dlubal_rfem.run_calculation", "execute", True),
    ]

    policy = build_interrupt_policy(tools)

    assert "dlubal_rfem.get_active_model_info" not in policy
    assert policy["dlubal_rfem.run_calculation"]["allowed_decisions"] == ["approve", "reject"]


def test_build_interrupt_policy_respects_registry_interrupt_flag() -> None:
    tools = [make_tool("native.export_file", "export", False)]

    policy = build_interrupt_policy(tools)

    assert policy == {}
