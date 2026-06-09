import { formatJsonValue, isRecord, parseMaybeJson, stringValue } from "./values";
import type { ToolCallDisplayStatus } from "../types";

export type ToolCallSnapshot = {
  callId: string;
  name: string;
  input: unknown;
  output?: unknown;
  status: ToolCallDisplayStatus;
  error?: string;
  namespace?: string[];
};

export type DlubalToolSummary = {
  status?: string;
  query?: string;
  citations: string[];
  error?: string | null;
};

export type SearchResultSummary = {
  title?: string;
  url?: string;
  content?: string;
};

export type McpToolNameParts = {
  server: string;
  tool: string;
  isControl: boolean;
};

export function formatToolValue(value: unknown): string {
  return formatJsonValue(value);
}

export function normalizeToolOutput(output: unknown): unknown {
  if (isRecord(output) && "content" in output) {
    return parseMaybeJson(output.content);
  }
  return parseMaybeJson(output);
}

export function withoutVerboseFields(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(withoutVerboseFields);
  }
  if (!isRecord(value)) {
    return value;
  }
  return Object.fromEntries(
    Object.entries(value)
      .filter(([key]) => key !== "raw_content")
      .map(([key, entryValue]) => [key, withoutVerboseFields(entryValue)]),
  );
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error ?? "工具调用失败");
}

export function parseDlubalToolSummary(toolCall: ToolCallSnapshot): DlubalToolSummary | null {
  if (toolCall.name !== "search_dlubal_knowledge") {
    return null;
  }

  const args = isRecord(toolCall.input) ? toolCall.input as { query?: unknown } : {};
  const result = isRecord(toolCall.output)
    ? toolCall.output as { status?: unknown; query?: unknown; hits?: unknown; error?: unknown }
    : {};
  const hits = Array.isArray(result.hits) ? result.hits : [];
  const citations = hits
    .map((hit) => {
      if (!isRecord(hit)) {
        return null;
      }
      const citation = stringValue(hit.citation);
      const title = stringValue(hit.title);
      return citation ?? title ?? null;
    })
    .filter((citation): citation is string => Boolean(citation));

  return {
    status: stringValue(result.status),
    query: stringValue(result.query) ?? stringValue(args.query),
    citations,
    error: result.error == null ? null : String(result.error),
  };
}

export function truncateText(value: string, maxLength = 180): string {
  return value.length > maxLength ? `${value.slice(0, maxLength).trim()}...` : value;
}

export function toolQuery(input: unknown, output: unknown): string | undefined {
  if (isRecord(input)) {
    for (const key of ["query", "city", "location", "place", "keyword", "url"]) {
      const value = stringValue(input[key]);
      if (value) {
        return value;
      }
    }
  }
  if (isRecord(output)) {
    return stringValue(output.query);
  }
  return undefined;
}

export function searchAnswer(output: unknown): string | undefined {
  if (typeof output === "string" && output.trim()) {
    return truncateText(output.trim());
  }
  if (!isRecord(output)) {
    return undefined;
  }
  for (const key of ["answer", "summary", "content", "text", "result"]) {
    const value = stringValue(output[key]);
    if (value) {
      return truncateText(value);
    }
  }
  return undefined;
}

export function searchResults(output: unknown): SearchResultSummary[] {
  if (!isRecord(output) || !Array.isArray(output.results)) {
    return [];
  }
  return output.results
    .filter(isRecord)
    .map((result) => ({
      title: stringValue(result.title),
      url: stringValue(result.url),
      content: stringValue(result.content),
    }))
    .filter((result) => result.title || result.url || result.content);
}

export function parseMcpToolName(name: string): McpToolNameParts | null {
  const normalized = name.trim();
  if (normalized === "mcp_connect") {
    return { server: "mcp", tool: "connect", isControl: true };
  }
  if (normalized === "mcp_list_servers") {
    return { server: "mcp", tool: "list_servers", isControl: true };
  }
  if (!normalized.startsWith("mcp__")) {
    return null;
  }

  const body = normalized.slice("mcp__".length);
  const separatorIndex = body.indexOf("__");
  if (separatorIndex <= 0 || separatorIndex >= body.length - 2) {
    return null;
  }

  return {
    server: body.slice(0, separatorIndex),
    tool: body.slice(separatorIndex + 2),
    isControl: false,
  };
}

export function isWebSearchTool(name: string): boolean {
  const normalized = name.trim().toLowerCase();
  return (
    /^tavily([_-]|$)/.test(normalized) ||
    normalized === "web_search" ||
    normalized.startsWith("web_search_") ||
    /^web[-_]?.*search/.test(normalized)
  );
}

export function toolStatusLabel(status: ToolCallDisplayStatus): string {
  if (status === "waiting") {
    return "等待结果";
  }
  if (status === "finished") {
    return "完成";
  }
  if (status === "error") {
    return "失败";
  }
  return "运行中";
}

export function toolStatusClass(status: ToolCallDisplayStatus): string {
  if (status === "waiting") {
    return "waiting";
  }
  if (status === "finished") {
    return "completed";
  }
  return status;
}
