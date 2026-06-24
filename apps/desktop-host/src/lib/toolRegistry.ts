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
export type ProviderSessionMode = "stateless" | "stateful";
export type ProviderReloadPolicy = "graph_rebuild" | "dynamic_filter";
export type ToolDomain =
  | "web"
  | "rfem"
  | "engineering_software"
  | "knowledge"
  | "workspace"
  | "frontend"
  | "system";
export type ToolCapability =
  | "search"
  | "read"
  | "create"
  | "update"
  | "delete"
  | "execute"
  | "export";
export type ToolOrigin = "framework" | "builtin" | "plugin" | "manifest";
export type ToolExecution = "server" | "mcp" | "client";
export type ToolUiPlacement = "composer" | "tool_menu" | "mcp_menu" | "hidden";

export type ProviderUi = {
  icon?: string;
  order?: number;
  group?: string;
};

export type ToolRequirements = {
  env?: string[];
};

export type ToolUi = {
  icon?: string;
  order?: number;
  placement?: ToolUiPlacement;
  group?: string;
};

export type ToolProviderSnapshot = {
  id: string;
  name?: string;
  kind: ProviderKind;
  status: ProviderStatus;
  endpoint?: string;
  version?: string;
  description?: string;
  error?: string;
  sessionMode?: ProviderSessionMode;
  reloadPolicy?: ProviderReloadPolicy;
  ui?: ProviderUi;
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
  domain?: ToolDomain;
  capability?: ToolCapability;
  origin?: ToolOrigin;
  execution?: ToolExecution;
  requirements?: ToolRequirements;
  ui?: ToolUi;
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
