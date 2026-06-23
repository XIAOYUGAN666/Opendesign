from app.agent.capabilities.registry import load_builtin_capability_registry


def test_builtin_capabilities_include_system_status() -> None:
    registry = load_builtin_capability_registry()
    capability = registry.by_id("system_status")

    assert capability.domain == "system"
    assert capability.actions == ["read"]
    assert capability.risks == ["read"]
