import { isRecord, stringValue } from "./values";

export type DeepAgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

export type McpRunSnapshot = {
  enabledMcpServers: string[];
  enabledToolGroups: string[];
};

export type SubagentCard = {
  id: string;
  name: string;
  status: string;
};

function stringArray(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.map((item) => String(item ?? "").trim()).filter(Boolean);
}

export function normalizeDeepAgentTodos(value: unknown): DeepAgentTodo[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .filter(isRecord)
    .map((item) => {
      const content = stringValue(item.content);
      const status = stringValue(item.status);
      if (!content || !["pending", "in_progress", "completed"].includes(status ?? "")) {
        return null;
      }
      return { content, status: status as DeepAgentTodo["status"] };
    })
    .filter((item): item is DeepAgentTodo => Boolean(item));
}

export function normalizeMcpRunSnapshot(value: unknown): McpRunSnapshot {
  if (!isRecord(value)) {
    return { enabledMcpServers: [], enabledToolGroups: [] };
  }
  return {
    enabledMcpServers: stringArray(value.enabled_mcp_servers),
    enabledToolGroups: stringArray(value.enabled_tool_groups),
  };
}

export function subagentListFromStream(stream: unknown): SubagentCard[] {
  if (!isRecord(stream) || !(stream.subagents instanceof Map)) {
    return [];
  }
  return Array.from(stream.subagents.values())
    .filter(isRecord)
    .map((item) => ({
      id: stringValue(item.id) ?? "",
      name: stringValue(item.name) ?? "subagent",
      status: stringValue(item.status) ?? "started",
    }))
    .filter((item) => item.id)
    .sort((left, right) => left.id.localeCompare(right.id));
}
