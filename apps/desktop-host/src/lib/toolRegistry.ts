export type ProviderKind = "mcp" | "native" | "frontend";
export type ProviderStatus = "installed" | "running" | "stopped" | "error";
export type RiskLevel = "read" | "write" | "execute" | "export" | "external_effect" | "destructive";
export type DecisionType = "approve" | "reject" | "edit" | "respond";

export type ToolProviderSnapshot = {
  id: string;
  kind: ProviderKind;
  status: ProviderStatus;
  endpoint?: string;
  error?: string;
};

export type InterruptPolicy = {
  required: boolean;
  allowedDecisions: DecisionType[];
  description: string;
};

export type ToolSnapshot = {
  name: string;
  provider: string;
  kind: ProviderKind;
  risk: RiskLevel;
  enabled: boolean;
  description?: string;
  interrupt: InterruptPolicy;
};

export type ToolRegistrySnapshot = {
  revision: number;
  updatedAt: string;
  providers: ToolProviderSnapshot[];
  tools: ToolSnapshot[];
};

export function summarizeToolRegistry(snapshot: ToolRegistrySnapshot) {
  return {
    revision: snapshot.revision,
    runningProviders: snapshot.providers.filter((provider) => provider.status === "running").length,
    enabledTools: snapshot.tools.filter((tool) => tool.enabled).length,
  };
}
