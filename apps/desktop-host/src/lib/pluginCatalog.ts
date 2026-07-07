export type PluginInstallState = "not_installed" | "installed";

export type PluginCatalogEntry = {
  id: string;
  name: string;
  version: string;
  description: string;
  kind: "mcp" | "native" | "frontend";
  installState: PluginInstallState;
};

export type McpVisibleTool = {
  key: string;
  name: string;
  title?: string;
  description?: string;
  tags: string[];
  enabled: boolean;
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

export type McpServerLogEntry = {
  serverId: string;
  timestamp: string;
  sequence: number;
  stream: "stdout" | "stderr" | "lifecycle";
  message: string;
};
