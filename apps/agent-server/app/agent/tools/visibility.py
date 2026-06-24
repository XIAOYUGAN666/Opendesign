from __future__ import annotations

from pydantic import BaseModel, Field

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.tools.runtime_state import ToolRuntime, ToolRuntimeState


class ToolVisibility(BaseModel):
    visibleToolNames: list[str] = Field(default_factory=list)
    hiddenToolsWithReasons: list[dict[str, str]] = Field(default_factory=list)


def resolve_visible_tool_names(
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    policy: HarnessPolicy,
) -> list[str]:
    return resolve_tool_visibility(capabilities, runtime, policy).visibleToolNames


def resolve_tool_visibility(
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    policy: HarnessPolicy,
    inventory: ToolInventory | None = None,
) -> ToolVisibility:
    running_provider_ids = runtime.running_provider_ids()
    visible: list[str] = []
    hidden: list[dict[str, str]] = []
    provider_status = {
        provider.providerId: provider.status for provider in runtime.providers
    }
    inventory_by_name = (
        {item.name: item for item in inventory.items}
        if inventory is not None
        else {}
    )
    for tool in runtime.tools:
        reason = _hidden_reason(
            tool,
            capabilities,
            policy,
            running_provider_ids,
            provider_status,
            inventory_by_name,
            inventory is not None,
        )
        if reason is not None:
            hidden.append({"tool_name": tool.toolName, "reason": reason})
            continue
        visible.append(tool.toolName)
    return ToolVisibility(
        visibleToolNames=visible,
        hiddenToolsWithReasons=hidden,
    )


def _hidden_reason(
    tool: ToolRuntime,
    capabilities: CapabilityRegistry,
    policy: HarnessPolicy,
    running_provider_ids: set[str],
    provider_status: dict[str, str],
    inventory_by_name: dict[str, ToolInventoryItem],
    inventory_required: bool,
) -> str | None:
    if not tool.enabled:
        return "disabled"
    status = provider_status.get(tool.providerId, "unknown")
    if tool.providerId not in running_provider_ids:
        if status == "error":
            return "provider_error"
        if status == "stopped":
            return "provider_stopped"
        return "provider_unknown"
    try:
        capability = capabilities.by_id(tool.capabilityId)
    except KeyError:
        return "missing_capability_metadata"
    if capability.providerId != tool.providerId:
        return "capability_provider_mismatch"
    inventory_item = inventory_by_name.get(tool.toolName)
    if inventory_required and inventory_item is None:
        return "missing_tool_metadata"
    if inventory_item is not None and (
        inventory_item.capabilityId != tool.capabilityId
        or inventory_item.providerId != tool.providerId
    ):
        return "tool_metadata_mismatch"
    if capability.domain not in policy.allowedDomains:
        return "policy_blocked"
    if inventory_item is not None:
        action_allowed = inventory_item.action in policy.allowedActions
        risks = inventory_item.risks
    else:
        action_allowed = bool(set(capability.actions).intersection(policy.allowedActions))
        risks = capability.risks
    if not action_allowed:
        return "policy_blocked"
    if not set(risks).issubset(set(policy.allowedRisks)):
        return "policy_blocked"
    return None
