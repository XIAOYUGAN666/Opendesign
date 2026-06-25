import {
  findCapability,
  type CapabilityRegistrySnapshot,
  type CapabilitySnapshot,
} from "./capabilityRegistry";
import {
  findRuntimeProvider,
  unavailableReason,
  type RuntimeExecution,
  type RuntimeProviderStatus,
  type RuntimeUnavailableReason,
  type ToolRuntimeStateSnapshot,
} from "./toolRuntimeState";

export type ProviderKind = "mcp" | "native" | "frontend";
export type DecisionType = "approve" | "reject" | "edit" | "respond";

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
  execution: RuntimeExecution;
  approvalRequired: boolean;
  unavailableReason: RuntimeUnavailableReason;
};

export type CapabilityProviderItem = {
  id: string;
  name: string;
  kind: ProviderKind;
  status: RuntimeProviderStatus;
  endpoint?: string;
  description?: string;
  error?: string;
  sessionMode?: "stateful" | "stateless";
};

export type CapabilityToolItem = {
  name: string;
  displayName: string;
  provider: string;
  kind: ProviderKind;
  category: string;
  risk: string;
  enabled: boolean;
  description?: string;
  interrupt: {
    required: boolean;
    allowedDecisions: DecisionType[];
    description: string;
  };
  domain: string;
  capability?: string;
  execution: RuntimeExecution;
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
      action: tool.action || joinMetadata(capability?.actions, "unknown"),
      risk: joinMetadata(tool.risks, joinMetadata(capability?.risks, "unknown")),
      enabled: tool.enabled,
      execution: tool.execution,
      approvalRequired: capabilityRequiresApproval(capability),
      unavailableReason: unavailableReason(runtimeState, tool),
    };
  });
}

export function buildCapabilityProviders(
  registry: CapabilityRegistrySnapshot | null,
  runtimeState: ToolRuntimeStateSnapshot | null,
): CapabilityProviderItem[] {
  if (!registry || !runtimeState) return [];
  return runtimeState.providers.map((provider) => {
    const capability = registry.capabilities.find(
      (candidate) => candidate.providerId === provider.providerId,
    );
    return {
      id: provider.providerId,
      name: capability?.displayName || provider.providerId,
      kind: providerKind(capability),
      status: provider.status,
      endpoint: provider.endpoint,
      description: capability?.description,
      error: provider.status === "error" ? provider.message : undefined,
      sessionMode: provider.sessionMode,
    };
  });
}

export function buildCapabilityTools(
  registry: CapabilityRegistrySnapshot | null,
  runtimeState: ToolRuntimeStateSnapshot | null,
): CapabilityToolItem[] {
  return buildCapabilityItems(registry, runtimeState).map((item) =>
    capabilityToolItem(item),
  );
}

function capabilityToolItem(item: CapabilityItem): CapabilityToolItem {
  const firstRisk = firstToken(item.risk);
  const firstAction = firstToken(item.action);
  return {
    name: item.toolName,
    displayName: item.displayName,
    provider: item.providerId,
    kind: executionKind(item.execution),
    category: firstAction,
    risk: firstRisk,
    enabled: item.enabled,
    interrupt: {
      required: item.approvalRequired,
      allowedDecisions: item.approvalRequired
        ? ["approve", "edit", "reject", "respond"]
        : [],
      description: item.approvalRequired ? "Capability requires approval." : "",
    },
    domain: item.domain,
    capability: firstAction,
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
  if (status === "stopped") return "stopped";
  if (status === "error") return "error";
  return "unknown";
}

function providerKind(capability: CapabilitySnapshot | undefined): ProviderKind {
  if (capability?.execution === "mcp") return "mcp";
  if (capability?.execution === "client") return "frontend";
  return "native";
}

function executionKind(execution: RuntimeExecution): ProviderKind {
  if (execution === "mcp") return "mcp";
  if (execution === "client") return "frontend";
  return "native";
}

function firstToken(value: string) {
  return value.split(",")[0]?.trim() || "unknown";
}
