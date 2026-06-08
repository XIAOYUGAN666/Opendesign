import type {
  ModelCatalogResponse,
  ModelSelection,
} from "../chat/components/model-selector/modelSelectorTypes";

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

export type KnowledgeStatus = {
  status: "ready" | "no_index" | "stale" | "indexing" | "error" | string;
  enabled_source_count: number;
  indexed_source_count: number;
  chunk_count: number;
  last_indexed_at?: string | null;
  latest_job?: Partial<IndexJob> | null;
  error?: string | null;
};

export type ThreadCapabilities = {
  web_search_enabled: boolean;
  dlubal_knowledge_enabled: boolean;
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

export async function fetchKnowledgeStatus(): Promise<KnowledgeStatus> {
  return requestJson<KnowledgeStatus>("/api/admin/knowledge/status", { method: "GET" });
}

export async function fetchModelCatalog(): Promise<ModelCatalogResponse> {
  return requestJson<ModelCatalogResponse>("/api/models", { method: "GET" });
}

export async function saveThreadModelSelection(
  threadId: string,
  modelSelection: ModelSelection,
): Promise<ModelSelection> {
  const data = await requestJson<{ thread_id: string; model_selection: ModelSelection }>(
    `/api/threads/${threadId}/model-selection`,
    {
      method: "POST",
      body: JSON.stringify(modelSelection),
    },
  );
  return data.model_selection;
}

export async function rebuildKnowledgeIndex(): Promise<IndexJob> {
  const data = await requestJson<{ job: IndexJob }>("/api/admin/knowledge/index/rebuild", {
    method: "POST",
  });
  return data.job;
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
    dlubal_knowledge_enabled: data.dlubal_knowledge_enabled,
  };
}

export async function fetchThreadCapabilities(threadId: string): Promise<ThreadCapabilities> {
  const data = await requestJson<{ thread_id: string } & ThreadCapabilities>(
    `/api/threads/${threadId}/capabilities`,
    { method: "GET" },
  );
  return {
    web_search_enabled: data.web_search_enabled,
    dlubal_knowledge_enabled: data.dlubal_knowledge_enabled,
  };
}
