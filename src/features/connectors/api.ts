import type {
  McpCapabilityCatalog,
  McpConnector,
  McpConnectorLogs,
  McpConnectorListResponse,
  McpConnectorSecretStatus,
  McpConnectorStatus,
  ThreadMcpSettings,
} from "./types";

export type {
  McpCapabilityCatalog,
  McpCapabilityDescriptor,
  McpCatalogEntry,
  McpConnector,
  McpConnectorLogs,
  McpConnectorListResponse,
  McpConnectorSecretStatus,
  McpConnectorStatus,
  McpSkillInjection,
  ThreadConnectorMcpSettings,
  ThreadMcpSettings,
} from "./types";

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
    throw new Error(body || `MCP runtime API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchMcpConnectors(): Promise<McpConnector[]> {
  const data = await fetchMcpConnectorList();
  return data.items;
}

export async function fetchMcpConnectorList(): Promise<McpConnectorListResponse> {
  return requestJson<McpConnectorListResponse>("/api/mcp/connectors");
}

export async function fetchMcpCapabilities(id: string): Promise<McpCapabilityCatalog> {
  return requestJson<McpCapabilityCatalog>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/capabilities`,
  );
}

export async function fetchThreadMcpSettings(threadId: string): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(`/api/threads/${encodeURIComponent(threadId)}/mcp`);
}

export async function saveThreadMcpSettings(
  threadId: string,
  settings: Pick<ThreadMcpSettings, "catalog_revision" | "connectors">,
): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/threads/${encodeURIComponent(threadId)}/mcp`,
    { method: "PUT", body: JSON.stringify(settings) },
  );
}

export async function saveMcpConnectorSecret(
  id: string,
  key: string,
  value: string,
): Promise<McpConnectorSecretStatus> {
  return requestJson<McpConnectorSecretStatus>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/secrets`,
    { method: "POST", body: JSON.stringify({ key, value }) },
  );
}

export async function startMcpConnector(id: string): Promise<McpConnectorStatus> {
  return requestJson<McpConnectorStatus>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/start`,
    { method: "POST" },
  );
}

export async function stopMcpConnector(id: string): Promise<McpConnectorStatus> {
  return requestJson<McpConnectorStatus>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/stop`,
    { method: "POST" },
  );
}

export async function discoverMcpConnector(id: string): Promise<McpCapabilityCatalog> {
  return requestJson<McpCapabilityCatalog>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/discover`,
    { method: "POST" },
  );
}

export async function fetchMcpConnectorLogs(
  id: string,
  lines = 200,
): Promise<McpConnectorLogs> {
  return requestJson<McpConnectorLogs>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/logs?lines=${lines}`,
  );
}
