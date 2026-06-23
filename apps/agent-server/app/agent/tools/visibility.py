from __future__ import annotations

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.runtime_state import ToolRuntimeState


def resolve_visible_tool_names(
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    policy: HarnessPolicy,
) -> list[str]:
    running_provider_ids = runtime.running_provider_ids()
    visible: list[str] = []
    for tool in runtime.tools:
        if not tool.enabled or tool.providerId not in running_provider_ids:
            continue
        capability = capabilities.by_id(tool.capabilityId)
        if capability.domain not in policy.allowedDomains:
            continue
        if not set(capability.actions).intersection(policy.allowedActions):
            continue
        if not set(capability.risks).issubset(set(policy.allowedRisks)):
            continue
        visible.append(tool.toolName)
    return visible
