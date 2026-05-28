export type KnowledgeSource = {
  id: string;
  type: "pdf" | "url" | string;
  path_or_url: string;
  title: string;
  category: string;
  enabled: boolean;
  status: string;
  content_hash?: string;
  last_indexed_at?: string | null;
  error?: string | null;
};

export type SourceScanResponse = {
  root: string;
  summary: {
    pdf: number;
    url: number;
  };
  items: KnowledgeSource[];
};

export type SourceImportResponse = {
  summary: {
    pdf: number;
    url: number;
  };
  items: KnowledgeSource[];
};

export type IndexJob = {
  id: string;
  mode: string;
  status: string;
  progress: number;
  started_at: string;
  finished_at?: string | null;
  error?: string | null;
};

export type RfemMcpConfig = {
  name: string;
  transport: string;
  url: string;
  enabled: boolean;
  timeout_seconds: number;
  retries: number;
};

export type RfemConnectionResult = {
  ok: boolean;
  url: string;
  status_code?: number;
  error?: string;
};

export type ToolPolicy = {
  server: string;
  tool_name: string;
  risk_level: string;
  requires_confirmation: boolean;
  enabled: boolean;
};

export type ToolAuditLog = {
  id: number;
  created_at: string;
  server: string;
  tool_name: string;
  decision: string;
  args_json: string;
};

const ADMIN_API_URL =
  (import.meta.env.VITE_OPENDESIGN_ADMIN_API_URL as string | undefined)?.replace(/\/$/, "") ||
  (import.meta.env.VITE_LANGGRAPH_API_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://127.0.0.1:2024";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${ADMIN_API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(body || `Admin API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchKnowledgeSources(): Promise<KnowledgeSource[]> {
  const data = await requestJson<{ items: KnowledgeSource[] }>("/api/admin/knowledge/sources");
  return data.items;
}

export async function scanKnowledgeSources(): Promise<SourceScanResponse> {
  return requestJson<SourceScanResponse>("/api/admin/knowledge/sources/scan", { method: "POST" });
}

export async function importKnowledgeSources(sources: string[], category: string): Promise<SourceImportResponse> {
  return requestJson<SourceImportResponse>("/api/admin/knowledge/sources/import", {
    method: "POST",
    body: JSON.stringify({ sources, category }),
  });
}

export async function fetchIndexJobs(): Promise<IndexJob[]> {
  const data = await requestJson<{ items: IndexJob[] }>("/api/admin/knowledge/index-jobs");
  return data.items;
}

export async function rebuildKnowledgeIndex(): Promise<IndexJob> {
  const data = await requestJson<{ job: IndexJob }>("/api/admin/knowledge/index/rebuild", {
    method: "POST",
  });
  return data.job;
}

export async function fetchRfemMcpConfig(): Promise<RfemMcpConfig> {
  return requestJson<RfemMcpConfig>("/api/admin/mcp/rfem");
}

export async function testRfemMcpConnection(): Promise<RfemConnectionResult> {
  return requestJson<RfemConnectionResult>("/api/admin/mcp/rfem/test", { method: "POST" });
}

export async function fetchToolPolicies(): Promise<ToolPolicy[]> {
  const data = await requestJson<{ items: ToolPolicy[] }>("/api/admin/mcp/tools");
  return data.items;
}

export async function fetchToolAuditLogs(): Promise<ToolAuditLog[]> {
  const data = await requestJson<{ items: ToolAuditLog[] }>("/api/admin/mcp/audit");
  return data.items;
}
