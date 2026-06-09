export type ConnectorDependencyStatus = {
  ok: boolean;
  python_exists: boolean;
  requirements_exists: boolean;
  install_command: string;
};

export type ConnectorSecretStatus = {
  configured: boolean;
  key_name: string;
  config_path: string;
};

export type McpConnector = {
  id: string;
  display_name: string;
  vendor: string;
  user_scope: boolean;
  enabled: boolean;
  status: string;
  running: boolean;
  pid?: number | null;
  url: string;
  host: string;
  port: number;
  transport: string;
  module: string;
  python: string;
  key_name: string;
  enable_script_tool: boolean;
  requirements_path: string;
  dependency_status: ConnectorDependencyStatus;
  secret: ConnectorSecretStatus;
  last_error?: string | null;
};

export type ConnectorTool = {
  name: string;
  mcp_tool_name?: string;
  description?: string;
  risk_level: "read" | "high" | string;
  read_only: boolean;
  requires_confirmation: boolean;
};

const MCP_API_URL =
  (import.meta.env.VITE_OPENDESIGN_ADMIN_API_URL as string | undefined)?.replace(/\/$/, "") ||
  (import.meta.env.VITE_LANGGRAPH_API_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://127.0.0.1:2024";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${MCP_API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(body || `MCP connector API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchMcpConnectors(): Promise<McpConnector[]> {
  const data = await requestJson<{ items: McpConnector[] }>("/api/mcp/connectors");
  return data.items;
}

export async function enableMcpConnector(id: string): Promise<McpConnector> {
  return requestJson<McpConnector>(`/api/mcp/connectors/${id}/enable`, { method: "POST" });
}

export async function disableMcpConnector(id: string): Promise<McpConnector> {
  return requestJson<McpConnector>(`/api/mcp/connectors/${id}/disable`, { method: "POST" });
}

export async function startMcpConnector(id: string): Promise<McpConnector> {
  return requestJson<McpConnector>(`/api/mcp/connectors/${id}/start`, { method: "POST" });
}

export async function stopMcpConnector(id: string): Promise<McpConnector> {
  return requestJson<McpConnector>(`/api/mcp/connectors/${id}/stop`, { method: "POST" });
}

export async function saveMcpConnectorSecret(
  id: string,
  keyName: string,
  apiKey: string,
): Promise<ConnectorSecretStatus> {
  return requestJson<ConnectorSecretStatus>(`/api/mcp/connectors/${id}/secrets`, {
    method: "POST",
    body: JSON.stringify({ key_name: keyName, api_key: apiKey }),
  });
}

export async function fetchMcpConnectorTools(id: string): Promise<ConnectorTool[]> {
  const data = await requestJson<{ items: ConnectorTool[] }>(`/api/mcp/connectors/${id}/tools`);
  return data.items;
}

