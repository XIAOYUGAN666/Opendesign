import {
  findCapability,
  type CapabilityRegistrySnapshot,
  type CapabilitySnapshot,
} from "./capabilityRegistry";
import type {
  ProviderKind,
  ProviderStatus,
  RiskLevel,
  ToolCapability,
  ToolDomain,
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
  risk: string;
  enabled: boolean;
  execution: ToolExecution;
  approvalRequired: boolean;
  unavailableReason: RuntimeUnavailableReason;
};

export function buildCapabilityItems(
  registry: CapabilityRegistrySnapshot | null,
  runtimeState: ToolRuntimeStateSnapshot | null,
): CapabilityItem[] {
  if (!registry || !runtimeState) return [];
  return runtimeState.tools.map((tool) => {
    const capability = findCapability(registry, tool.capabilityId);
    const providerStatus = normalizeProviderStatus(
      findRuntimeProvider(runtimeState, tool.providerId)?.status,
    );

    return {
      toolName: tool.toolName,
      displayName: tool.toolName,
      providerId: tool.providerId,
      providerName: capability?.displayName || tool.providerId,
      providerStatus,
      domain: capability?.domain || "unknown",
      action: joinMetadata(capability?.actions, "unknown"),
      risk: joinMetadata(capability?.risks, "unknown"),
      enabled: tool.enabled,
      execution: tool.execution,
      approvalRequired: capabilityRequiresApproval(capability),
      unavailableReason: unavailableReason(runtimeState, tool),
    };
  });
}

export function buildLegacyToolRegistrySnapshot(
  registry: CapabilityRegistrySnapshot | null,
  runtimeState: ToolRuntimeStateSnapshot | null,
): ToolRegistrySnapshot | null {
  if (!registry || !runtimeState) return null;
  const providers = buildLegacyProviders(registry, runtimeState);
  const tools = buildCapabilityItems(registry, runtimeState).map((item) =>
    legacyToolSnapshot(item),
  );
  return {
    revision: runtimeState.revision,
    updatedAt: new Date(0).toISOString(),
    providers,
    tools,
  };
}

function buildLegacyProviders(
  registry: CapabilityRegistrySnapshot,
  runtimeState: ToolRuntimeStateSnapshot,
): ToolProviderSnapshot[] {
  return runtimeState.providers.map((provider) => {
    const capability = registry.capabilities.find(
      (candidate) => candidate.providerId === provider.providerId,
    );
    return {
      id: provider.providerId,
      name: capability?.displayName || provider.providerId,
      kind: providerKind(capability),
      status: legacyProviderStatus(provider.status),
      description: capability?.description,
      error: provider.status === "error" ? provider.message : undefined,
      sessionMode: capability?.execution === "mcp" ? "stateful" : "stateless",
      reloadPolicy: "dynamic_filter",
    };
  });
}

function legacyToolSnapshot(item: CapabilityItem): ToolSnapshot {
  const firstRisk = firstToken(item.risk);
  const firstAction = firstToken(item.action);
  return {
    name: item.toolName,
    displayName: item.displayName,
    provider: item.providerId,
    kind: executionKind(item.execution),
    category: firstAction,
    risk: riskLevel(firstRisk),
    enabled: item.enabled,
    interrupt: {
      required: item.approvalRequired,
      allowedDecisions: item.approvalRequired
        ? ["approve", "edit", "reject", "respond"]
        : [],
      description: item.approvalRequired ? "Capability requires approval." : "",
    },
    domain: item.domain as ToolDomain,
    capability: toolCapability(firstAction),
    execution: item.execution,
  };
}

function capabilityRequiresApproval(capability: CapabilitySnapshot | null) {
  if (!capability) return false;
  const interrupt = profileRecord(capability.profiles?.interrupt);
  if (interrupt?.required === true) return true;
  return capability.risks.some((risk) =>
    ["write", "destructive", "expensive", "external_effect"].includes(risk),
  );
}

function profileRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function joinMetadata(values: string[] | undefined, fallback: string) {
  return values && values.length > 0 ? values.join(", ") : fallback;
}

function normalizeProviderStatus(status?: string): RuntimeProviderStatus {
  if (status === "running") return "running";
  if (status === "stopped" || status === "installed") return "stopped";
  if (status === "error") return "error";
  return "unknown";
}

function providerKind(capability: CapabilitySnapshot | undefined): ProviderKind {
  if (capability?.execution === "mcp") return "mcp";
  if (capability?.execution === "client") return "frontend";
  return "native";
}

function legacyProviderStatus(status: RuntimeProviderStatus): ProviderStatus {
  if (
    status === "running" ||
    status === "stopped" ||
    status === "error"
  ) {
    return status;
  }
  return "stopped";
}

function executionKind(execution: ToolExecution): ProviderKind {
  if (execution === "mcp") return "mcp";
  if (execution === "client") return "frontend";
  return "native";
}

function riskLevel(risk: string): RiskLevel {
  if (
    risk === "read" ||
    risk === "write" ||
    risk === "execute" ||
    risk === "export" ||
    risk === "external_effect" ||
    risk === "destructive"
  ) {
    return risk;
  }
  return "read";
}

function toolCapability(action: string): ToolCapability | undefined {
  if (
    action === "search" ||
    action === "read" ||
    action === "create" ||
    action === "update" ||
    action === "delete" ||
    action === "execute" ||
    action === "export"
  ) {
    return action;
  }
  return undefined;
}

function firstToken(value: string) {
  return value.split(",")[0]?.trim() || "unknown";
}
