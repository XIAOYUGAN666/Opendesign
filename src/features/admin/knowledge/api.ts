import type {
  KnowledgeConfig,
  KnowledgeJob,
  KnowledgeSource,
  KnowledgeSummary,
  RetrievalResult,
} from "./types";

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
    throw new Error(body || `请求失败：${response.status}`);
  }
  return (await response.json()) as T;
}

async function requestForm<T>(path: string, formData: FormData): Promise<T> {
  const response = await fetch(`${ADMIN_API_URL}${path}`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(body || `请求失败：${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchKnowledgeSources(): Promise<KnowledgeSource[]> {
  const data = await requestJson<{ items: KnowledgeSource[] }>("/api/admin/knowledge/sources");
  return data.items;
}

export async function uploadKnowledgeFiles(files: File[], parseNow: boolean): Promise<{ summary: KnowledgeSummary }> {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  formData.append("parse_now", String(parseNow));
  return requestForm<{ summary: KnowledgeSummary }>("/api/admin/knowledge/files/upload", formData);
}

export async function importKnowledgeFilePaths(
  paths: string[],
  parseNow: boolean,
): Promise<{ summary: KnowledgeSummary }> {
  return requestJson<{ summary: KnowledgeSummary }>("/api/admin/knowledge/files/import-paths", {
    method: "POST",
    body: JSON.stringify({ paths, parse_now: parseNow }),
  });
}

export async function addKnowledgeDirectory(path: string, parseNow: boolean): Promise<{ summary: KnowledgeSummary }> {
  return requestJson<{ summary: KnowledgeSummary }>("/api/admin/knowledge/directories", {
    method: "POST",
    body: JSON.stringify({ path, parse_now: parseNow }),
  });
}

export async function addKnowledgeUrls(urls: string[], parseNow: boolean): Promise<{ summary: KnowledgeSummary }> {
  return requestJson<{ summary: KnowledgeSummary }>("/api/admin/knowledge/urls", {
    method: "POST",
    body: JSON.stringify({ urls, parse_now: parseNow }),
  });
}

export async function runRetrievalTest(request: {
  query: string;
  similarity_threshold?: number;
  vector_weight?: number;
  top_k?: number;
  source_ids?: string[];
}): Promise<RetrievalResult> {
  return requestJson<RetrievalResult>("/api/admin/knowledge/retrieval-test", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function fetchKnowledgeJobs(): Promise<KnowledgeJob[]> {
  const data = await requestJson<{ items: KnowledgeJob[] }>("/api/admin/knowledge/jobs");
  return data.items;
}

export async function fetchKnowledgeLogs(): Promise<KnowledgeJob[]> {
  const data = await requestJson<{ items: KnowledgeJob[] }>("/api/admin/knowledge/logs");
  return data.items;
}

export async function fetchKnowledgeConfig(): Promise<KnowledgeConfig> {
  return requestJson<KnowledgeConfig>("/api/admin/knowledge/config");
}

export async function saveKnowledgeConfig(config: KnowledgeConfig): Promise<KnowledgeConfig> {
  return requestJson<KnowledgeConfig>("/api/admin/knowledge/config", {
    method: "PUT",
    body: JSON.stringify(config),
  });
}

export async function parseKnowledgeSource(sourceId: string): Promise<void> {
  await requestJson(`/api/admin/knowledge/sources/${encodeURIComponent(sourceId)}/parse`, {
    method: "POST",
  });
}

export async function deleteKnowledgeSource(sourceId: string): Promise<void> {
  await requestJson(`/api/admin/knowledge/sources/${encodeURIComponent(sourceId)}`, {
    method: "DELETE",
  });
}
