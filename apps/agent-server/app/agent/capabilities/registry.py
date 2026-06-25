from __future__ import annotations

from pathlib import Path

import yaml

from app.agent.capabilities.models import CapabilityRegistry

DEFAULTS_PATH = Path(__file__).with_name("defaults.yaml")


def load_capability_registry(path: Path) -> CapabilityRegistry:
    return CapabilityRegistry.model_validate(
        yaml.safe_load(path.read_text(encoding="utf-8"))
    )


def load_builtin_capability_registry() -> CapabilityRegistry:
    return load_capability_registry(DEFAULTS_PATH)


def merge_builtin_capabilities(registry: CapabilityRegistry) -> CapabilityRegistry:
    builtin_registry = load_builtin_capability_registry()
    capability_ids = {
        capability.capabilityId for capability in registry.capabilities
    }
    missing_capabilities = [
        capability
        for capability in builtin_registry.capabilities
        if capability.capabilityId not in capability_ids
    ]
    if not missing_capabilities:
        return registry
    return CapabilityRegistry(
        version=registry.version,
        capabilities=[*registry.capabilities, *missing_capabilities],
    )
