export type RuntimeProviderStatus = "running" | "stopped" | "error" | "unknown";
export type RuntimeExecution = "server" | "mcp" | "client";
export type RuntimeToolUiPlacement = "hidden" | "toolbar" | "panel";
export type RuntimeUnavailableReason =
  | "disabled"
  | "provider_stopped"
  | "provider_error"
  | "provider_unknown"
  | "available";

export type ProviderRuntimeSnapshot = {
  providerId: string;
  status: RuntimeProviderStatus;
  endpoint?: string;
  sessionMode?: "stateful" | "stateless";
  message?: string;
};

export type ToolRuntimeUi = {
  placement?: RuntimeToolUiPlacement;
};

export type ToolRuntimeSnapshot = {
  toolName: string;
  capabilityId: string;
  providerId: string;
  action: string;
  risks: string[];
  enabled: boolean;
  execution: RuntimeExecution;
  ui?: ToolRuntimeUi;
};

export type ToolRuntimeStateSnapshot = {
  version: number;
  revision: number;
  providers: ProviderRuntimeSnapshot[];
  tools: ToolRuntimeSnapshot[];
};

export function summarizeToolRuntimeState(snapshot: ToolRuntimeStateSnapshot) {
  return {
    revision: snapshot.revision,
    runningProviders: snapshot.providers.filter(
      (provider) => provider.status === "running",
    ).length,
    enabledTools: snapshot.tools.filter((tool) => tool.enabled).length,
  };
}

export function findRuntimeProvider(
  snapshot: ToolRuntimeStateSnapshot | null,
  providerId: string,
) {
  return (
    snapshot?.providers.find((provider) => provider.providerId === providerId) ??
    null
  );
}

export function toolsForRuntimeProvider(
  snapshot: ToolRuntimeStateSnapshot | null,
  providerId: string,
) {
  return snapshot?.tools.filter((tool) => tool.providerId === providerId) ?? [];
}

export function unavailableReason(
  snapshot: ToolRuntimeStateSnapshot,
  tool: ToolRuntimeSnapshot,
): RuntimeUnavailableReason {
  if (!tool.enabled) return "disabled";
  const provider = findRuntimeProvider(snapshot, tool.providerId);
  if (!provider) return "provider_unknown";
  if (provider.status === "running") return "available";
  if (provider.status === "error") return "provider_error";
  return "provider_stopped";
}
