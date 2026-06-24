from __future__ import annotations

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.runtime_state import ToolRuntime, ToolRuntimeState


async def provider_status_workflow(state: dict) -> dict:
    capabilities: CapabilityRegistry = state["capabilityRegistry"]
    runtime: ToolRuntimeState = state["toolRuntimeState"]
    policy: HarnessPolicy | None = state.get("policy")
    provider_status = {
        provider.providerId: provider.status for provider in runtime.providers
    }

    rows = []
    for tool in runtime.tools:
        try:
            capability = capabilities.by_id(tool.capabilityId)
        except KeyError:
            rows.append(
                {
                    "toolName": tool.toolName,
                    "capabilityId": tool.capabilityId,
                    "providerId": tool.providerId,
                    "status": "missing_capability_metadata",
                }
            )
            continue
        status = _tool_status(tool, capability, provider_status, policy)
        rows.append(
            {
                "toolName": tool.toolName,
                "capabilityId": tool.capabilityId,
                "providerId": tool.providerId,
                "status": status,
            }
        )

    return {
        "providerStatus": rows,
        "providerRuntimeRevision": runtime.revision,
        "finalResponse": _summarize(rows),
    }


def _tool_status(
    tool: ToolRuntime,
    capability: Capability,
    provider_status: dict[str, str],
    policy: HarnessPolicy | None,
) -> str:
    status = provider_status.get(tool.providerId, "unknown")
    if status == "error":
        return "provider_error"
    if status != "running":
        return "provider_stopped"
    if not tool.enabled:
        return "disabled"
    if policy is not None and _policy_blocks(capability, policy):
        return "policy_blocked"
    return "available"


def _policy_blocks(capability: Capability, policy: HarnessPolicy) -> bool:
    if capability.domain not in policy.allowedDomains:
        return True
    if not set(capability.actions).intersection(policy.allowedActions):
        return True
    return not set(capability.risks).issubset(set(policy.allowedRisks))


def _summarize(rows: list[dict[str, str]]) -> str:
    return "; ".join(f"{row['toolName']}={row['status']}" for row in rows)
