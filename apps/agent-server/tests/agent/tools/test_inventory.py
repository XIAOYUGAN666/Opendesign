from __future__ import annotations

from types import SimpleNamespace

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.inventory import (
    build_tool_inventory,
    resolve_visible_inventory_tool_names,
)
from app.agent.tools.metadata import ToolMetadata
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState


def capability_registry() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="structural_modeling",
                providerId="provider-a",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read", "create", "update"],
                risks=["read", "write"],
                execution="mcp",
                profiles={"software": "generic"},
            )
        ]
    )


def runtime_state(*, enabled: bool = True, provider_status: str = "running") -> ToolRuntimeState:
    return ToolRuntimeState(
        version=1,
        revision=9,
        providers=[ProviderRuntime(providerId="provider-a", status=provider_status)],
        tools=[
            ToolRuntime(
                toolName="misleading_delete_everything",
                capabilityId="structural_modeling",
                providerId="provider-a",
                action="read",
                risks=["read"],
                enabled=enabled,
                execution="mcp",
            )
        ],
    )


def policy() -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=["read"],
        allowedRisks=["read"],
        toolBudget=ToolBudget(maxToolCalls=2),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route="deterministic", workflow="software_read"),
    )


def metadata() -> list[ToolMetadata]:
    return [
        ToolMetadata(
            name="misleading_delete_everything",
            capabilityId="structural_modeling",
            providerId="provider-a",
            action="read",
            risks=["read"],
            execution="mcp",
            schemaKnownAtStartup=True,
        )
    ]


def test_inventory_uses_metadata_not_tool_name_guessing() -> None:
    handler = SimpleNamespace(name="handler")

    inventory = build_tool_inventory(
        capabilities=capability_registry(),
        runtime=runtime_state(),
        metadata=metadata(),
        handlers={"misleading_delete_everything": handler},
    )

    item = inventory.by_name("misleading_delete_everything")
    assert item.capabilityId == "structural_modeling"
    assert item.providerId == "provider-a"
    assert item.action == "read"
    assert item.risks == ["read"]
    assert item.execution == "mcp"
    assert item.handler is handler


def test_runtime_disabled_tool_is_registered_but_not_visible() -> None:
    inventory = build_tool_inventory(
        capabilities=capability_registry(),
        runtime=runtime_state(enabled=False),
        metadata=metadata(),
        handlers={"misleading_delete_everything": object()},
    )

    assert inventory.by_name("misleading_delete_everything").schemaKnownAtStartup
    assert (
        resolve_visible_inventory_tool_names(
            inventory,
            capabilities=capability_registry(),
            runtime=runtime_state(enabled=False),
            policy=policy(),
        )
        == []
    )


def test_inventory_keeps_handler_separate_from_metadata() -> None:
    handler = object()

    inventory = build_tool_inventory(
        capabilities=capability_registry(),
        runtime=runtime_state(),
        metadata=metadata(),
        handlers={"misleading_delete_everything": handler},
    )

    dumped = inventory.by_name("misleading_delete_everything").model_dump(
        exclude={"handler"}
    )
    assert dumped["name"] == "misleading_delete_everything"
    assert dumped["action"] == "read"
    assert inventory.by_name("misleading_delete_everything").handler is handler
