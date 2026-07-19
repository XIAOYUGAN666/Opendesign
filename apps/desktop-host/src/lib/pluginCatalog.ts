export type PluginInstallState = "not_installed" | "installed";

export type PluginCatalogEntry = {
  id: string;
  connectorInstanceId?: string;
  name: string;
  version: string;
  description: string;
  kind: "mcp" | "native" | "frontend";
  installState: PluginInstallState;
};

export type McpToolAnnotations = {
  title?: string;
  readOnlyHint?: boolean;
  destructiveHint?: boolean;
  idempotentHint?: boolean;
  openWorldHint?: boolean;
};

export type McpVisibleTool = {
  key: string;
  name: string;
  title?: string;
  description?: string;
  tags: string[];
  enabled: boolean;
  annotations: McpToolAnnotations;
};

export type McpVisibleToolsSnapshot = {
  serverId: string;
  tools: McpVisibleTool[];
};

export type McpServerSnapshot = {
  serverId: string;
  status: "stopped" | "running" | "error";
  url?: string | null;
  error?: string | null;
};

export type McpServerUninstallResult = {
  serverId: string;
  connectorInstanceId: string;
};

export type McpServerLogEntry = {
  serverId: string;
  timestamp: string;
  sequence: number;
  stream: "stdout" | "stderr" | "lifecycle";
  message: string;
};
