from __future__ import annotations

import json
from pathlib import Path

from app.agent.permissions import build_interrupt_policy
from app.tool_registry.schema import ToolSnapshot


MANIFEST_PATH = (
    Path(__file__).parents[4]
    / "packages"
    / "mcp-servers"
    / "dlubal-rfem"
    / "manifest.json"
)


def manifest_tools() -> list[ToolSnapshot]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return [
        ToolSnapshot.model_validate(
            {
                "name": item["name"],
                "displayName": item["displayName"],
                "provider": manifest["id"],
                "kind": "mcp",
                "category": item["category"],
                "risk": item["risk"],
                "enabled": item["enabledByDefault"],
                "description": item["description"],
                "source": "manifest",
                "interrupt": item["interrupt"],
            }
        )
        for item in manifest["tools"]
    ]


def test_rfem_manifest_has_complete_approval_matrix() -> None:
    tools = manifest_tools()
    policy = build_interrupt_policy(tools)

    assert len(tools) == 18
    assert "dlubal_rfem.start_rfem" not in policy
    assert "dlubal_rfem.health_check" not in policy
    assert "dlubal_rfem.get_active_model_info" not in policy
    assert "dlubal_rfem.run_rfem_script" in policy
    assert "dlubal_rfem.run_calculation" in policy
    assert "dlubal_rfem.create_model" in policy
    assert "dlubal_rfem.close_all_models" in policy
    assert all(
        item["allowed_decisions"] == ["approve", "reject"]
        for item in policy.values()
    )


def test_build_interrupt_policy_excludes_disabled_dangerous_tool() -> None:
    tool = next(
        item for item in manifest_tools() if item.name == "dlubal_rfem.run_rfem_script"
    )
    disabled = tool.model_copy(update={"enabled": False})

    assert build_interrupt_policy([disabled]) == {}
