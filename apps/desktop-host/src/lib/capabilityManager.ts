import type {
  RiskLevel,
  ToolExecution,
  ToolProviderSnapshot,
  ToolRegistrySnapshot,
  ToolSnapshot,
} from "./toolRegistry";
import {
  findRuntimeProvider,
  unavailableReason,
  type RuntimeProviderStatus,
  type RuntimeUnavailableReason,
  type ToolRuntimeSnapshot,
  type ToolRuntimeStateSnapshot,
} from "./toolRuntimeState";

export type CapabilityItem = {
  toolName: string;
  displayName: string;
  providerId: string;
  providerName: string;
  providerStatus: RuntimeProviderStatus;
  domain: string;
  action: string;
  risk: RiskLevel;
  enabled: boolean;
  execution: ToolExecution;
  approvalRequired: boolean;
  unavailableReason: RuntimeUnavailableReason;
};

export function buildCapabilityItems(
  registry: ToolRegistrySnapshot | null,
  runtimeState: ToolRuntimeStateSnapshot | null,
): CapabilityItem[] {
  if (!registry) return [];
  return registry.tools.map((tool) => {
    const provider = findRegistryProvider(registry, tool.provider);
    const runtimeTool = findRuntimeTool(runtimeState, tool.provider, tool.name);
    const providerStatus = normalizeProviderStatus(
      findRuntimeProvider(runtimeState, tool.provider)?.status ?? provider?.status,
    );
    const enabled = runtimeTool?.enabled ?? tool.enabled;

    return {
      toolName: tool.name,
      displayName: tool.displayName || tool.name,
      providerId: tool.provider,
      providerName: provider?.name || tool.provider,
      providerStatus,
      domain: displayDomain(tool.domain),
      action: tool.capability || tool.category || "unknown",
      risk: tool.risk,
      enabled,
      execution: runtimeTool?.execution ?? tool.execution ?? fallbackExecution(tool),
      approvalRequired: tool.interrupt.required,
      unavailableReason: runtimeTool
        ? unavailableReason(runtimeState!, runtimeTool)
        : unavailableReasonFromRegistry(enabled, providerStatus),
    };
  });
}

function findRegistryProvider(
  registry: ToolRegistrySnapshot,
  providerId: string,
): ToolProviderSnapshot | null {
  return registry.providers.find((provider) => provider.id === providerId) ?? null;
}

function findRuntimeTool(
  runtimeState: ToolRuntimeStateSnapshot | null,
  providerId: string,
  toolName: string,
): ToolRuntimeSnapshot | null {
  return (
    runtimeState?.tools.find(
      (tool) => tool.providerId === providerId && tool.toolName === toolName,
    ) ?? null
  );
}

function displayDomain(domain?: string) {
  if (!domain) return "system";
  if (domain === "rfem") return "engineering_software";
  return domain;
}

function fallbackExecution(tool: ToolSnapshot): ToolExecution {
  if (tool.kind === "mcp") return "mcp";
  if (tool.kind === "frontend") return "client";
  return "server";
}

function normalizeProviderStatus(status?: string): RuntimeProviderStatus {
  if (status === "running") return "running";
  if (status === "stopped" || status === "installed") return "stopped";
  if (status === "error") return "error";
  return "unknown";
}

function unavailableReasonFromRegistry(
  enabled: boolean,
  providerStatus: RuntimeProviderStatus,
): RuntimeUnavailableReason {
  if (!enabled) return "disabled";
  if (providerStatus === "running") return "available";
  if (providerStatus === "error") return "provider_error";
  if (providerStatus === "unknown") return "provider_unknown";
  return "provider_stopped";
}
