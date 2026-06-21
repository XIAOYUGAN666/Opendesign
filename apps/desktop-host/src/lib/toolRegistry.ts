export type ProviderKind = "mcp" | "native" | "frontend";
export type ProviderStatus =
  | "installed"
  | "starting"
  | "running"
  | "stopped"
  | "error";
export type RiskLevel = "read" | "write" | "execute" | "export" | "external_effect" | "destructive";
export type DecisionType = "approve" | "reject" | "edit" | "respond";
export type ToolCallStatus = "complete" | "error" | "running";

export type ToolProviderSnapshot = {
  id: string;
  name?: string;
  kind: ProviderKind;
  status: ProviderStatus;
  endpoint?: string;
  version?: string;
  description?: string;
  error?: string;
};

export type InterruptPolicy = {
  required: boolean;
  allowedDecisions: DecisionType[];
  description: string;
};

export type ToolSnapshot = {
  name: string;
  displayName?: string;
  provider: string;
  kind: ProviderKind;
  category?: string;
  risk: RiskLevel;
  enabled: boolean;
  description?: string;
  source?: string;
  interrupt: InterruptPolicy;
};

export type ToolRegistrySnapshot = {
  revision: number;
  updatedAt: string;
  providers: ToolProviderSnapshot[];
  tools: ToolSnapshot[];
};

export type ToolCallHistoryRecord = {
  id: string;
  providerId: string;
  toolName: string;
  status: ToolCallStatus;
  startedAt: string;
  durationMs: number;
  risk: RiskLevel;
  error?: string;
};

export function summarizeToolRegistry(snapshot: ToolRegistrySnapshot) {
  return {
    revision: snapshot.revision,
    runningProviders: snapshot.providers.filter((provider) => provider.status === "running").length,
    enabledTools: snapshot.tools.filter((tool) => tool.enabled).length,
  };
}

export function findProvider(
  snapshot: ToolRegistrySnapshot | null,
  providerId: string,
) {
  return snapshot?.providers.find((provider) => provider.id === providerId) ?? null;
}

export function toolsForProvider(
  snapshot: ToolRegistrySnapshot | null,
  providerId: string,
) {
  return snapshot?.tools.filter((tool) => tool.provider === providerId) ?? [];
}
