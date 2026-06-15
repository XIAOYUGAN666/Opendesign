export type KnowledgeStatus = {
  status: "ready" | "no_index" | "stale" | "indexing" | "error" | string;
  enabled_source_count: number;
  indexed_source_count: number;
  chunk_count: number;
  last_indexed_at?: string | null;
  latest_job?: {
    id?: string;
    status?: string;
    progress?: number;
    error_message?: string | null;
  } | null;
  error?: string | null;
};

export type ThreadCapabilities = {
  web_search_enabled: boolean;
  knowledge_enabled: boolean;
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
    throw new Error(body || `管理接口请求失败：${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchKnowledgeStatus(): Promise<KnowledgeStatus> {
  return requestJson<KnowledgeStatus>("/api/admin/knowledge/status", { method: "GET" });
}

export async function saveThreadCapabilities(
  threadId: string,
  capabilities: ThreadCapabilities,
): Promise<ThreadCapabilities> {
  const data = await requestJson<{ thread_id: string } & ThreadCapabilities>(
    `/api/threads/${threadId}/capabilities`,
    {
      method: "PUT",
      body: JSON.stringify(capabilities),
    },
  );
  return {
    web_search_enabled: data.web_search_enabled,
    knowledge_enabled: data.knowledge_enabled,
  };
}

export async function fetchThreadCapabilities(threadId: string): Promise<ThreadCapabilities> {
  const data = await requestJson<{ thread_id: string } & ThreadCapabilities>(
    `/api/threads/${threadId}/capabilities`,
    { method: "GET" },
  );
  return {
    web_search_enabled: data.web_search_enabled,
    knowledge_enabled: data.knowledge_enabled,
  };
}
