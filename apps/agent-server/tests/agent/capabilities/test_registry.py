from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.capabilities.registry import (
    load_builtin_capability_registry,
    merge_builtin_capabilities,
)


def test_builtin_capabilities_include_system_status() -> None:
    registry = load_builtin_capability_registry()
    capability = registry.by_id("system_status")

    assert capability.domain == "system"
    assert capability.actions == ["read"]
    assert capability.risks == ["read"]


def test_builtin_capabilities_include_web_search() -> None:
    registry = load_builtin_capability_registry()
    capability = registry.by_id("web_search")

    assert capability.providerId == "opendesign-system"
    assert capability.domain == "web"
    assert capability.resourceType == "external_web"
    assert capability.actions == ["search"]
    assert capability.risks == ["external_effect"]
    assert capability.execution == "server"


def test_merge_builtin_capabilities_adds_missing_web_search() -> None:
    registry = CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="rfem_software",
                providerId="dlubal-rfem-mcp_server",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read"],
                risks=["read"],
                execution="mcp",
            )
        ]
    )

    merged = merge_builtin_capabilities(registry)

    assert merged.by_id("rfem_software").providerId == "dlubal-rfem-mcp_server"
    assert merged.by_id("web_search").actions == ["search"]
    assert merged.by_id("system_status").actions == ["read"]
