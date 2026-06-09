import type {
  McpCapabilityCatalog,
  McpConnector,
  ThreadMcpSettings,
} from "./types";

export type {
  McpCapabilityCatalog,
  McpCapabilityDescriptor,
  McpCatalogEntry,
  McpConnector,
  McpConnectorStatus,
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
    throw new Error(body || `MCP extension API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchMcpConnectors(): Promise<McpConnector[]> {
  const data = await requestJson<{ catalog_revision?: string; items: McpConnector[] }>(
    "/api/mcp/extensions/connectors",
  );
  return data.items;
}

export async function fetchMcpCapabilities(id: string): Promise<McpCapabilityCatalog> {
  return requestJson<McpCapabilityCatalog>(
    `/api/mcp/extensions/connectors/${encodeURIComponent(id)}/capabilities`,
  );
}

export async function fetchThreadMcpSettings(threadId: string): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/mcp/extensions/threads/${encodeURIComponent(threadId)}`,
  );
}

export async function saveThreadMcpSettings(
  threadId: string,
  settings: Pick<
    ThreadMcpSettings,
    "enabled_connectors" | "enabled_tools" | "disabled_tools"
  >,
): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/mcp/extensions/threads/${encodeURIComponent(threadId)}`,
    { method: "PUT", body: JSON.stringify(settings) },
  );
}
