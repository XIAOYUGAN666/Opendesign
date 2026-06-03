import { FormEvent, KeyboardEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { BaseMessage } from "@langchain/core/messages";
import { AIMessage, HumanMessage } from "@langchain/core/messages";
import { useStream, type AssembledToolCall, type ToolCallStatus } from "@langchain/react";
import {
  Activity,
  BookOpen,
  Cable,
  CheckCircle2,
  Globe2,
  History,
  ListTodo,
  Loader2,
  PanelLeft,
  PanelRightClose,
  PanelRightOpen,
  Plus,
  RefreshCw,
  Search,
  SendHorizontal,
  ShieldAlert,
  Square,
} from "lucide-react";

import {
  fetchThreadCapabilities,
  fetchKnowledgeStatus,
  saveThreadCapabilities as persistThreadCapabilities,
  type KnowledgeStatus,
  type ThreadCapabilities,
} from "../features/admin/api";
import MarkdownMessage from "../features/chat/components/MarkdownMessage";
import "./ChatLayout.css";

type AgentState = {
  messages: unknown[];
  web_search_enabled?: boolean;
  dlubal_knowledge_enabled?: boolean;
  rfem_mcp_enabled?: boolean;
  last_knowledge_results?: unknown[];
  pending_tool_approval?: unknown;
  agent_todos?: unknown[];
  agent_tasks?: unknown[];
};

type MessageDerivedToolCall = {
  source: "message";
  name: string;
  callId: string;
  namespace: string[];
  input: unknown;
  output?: unknown;
  status: ToolCallStatus;
  error?: string;
};

type ToolCallView = AssembledToolCall | MessageDerivedToolCall;

type ToolCallSnapshot = {
  callId: string;
  name: string;
  input: unknown;
  output?: unknown;
  status: ToolCallStatus;
  error?: string;
  namespace?: string[];
};

type DlubalToolSummary = {
  status?: string;
  query?: string;
  citations: string[];
  error?: string | null;
};

type SearchResultSummary = {
  title?: string;
  url?: string;
  content?: string;
};

type AgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

type AgentTaskStatus = "pending" | "in_progress" | "completed";

type AgentTask = {
  id: string;
  subject: string;
  description: string;
  status: AgentTaskStatus;
  owner: string | null;
  blockedBy: string[];
  createdAt: string | undefined;
  updatedAt: string | undefined;
  isBlocked: boolean;
};

type AgentTaskFilter = "all" | "pending" | "in_progress" | "completed" | "blocked";

type ThreadSummary = {
  thread_id: string;
  created_at?: string;
  updated_at?: string;
  state_updated_at?: string;
  status?: string;
  values?: AgentState;
};

type InterruptView = {
  id?: string;
  value?: {
    kind?: string;
    tool_name?: string;
    risk_level?: string;
    args?: unknown;
    message?: string;
    allowed_decisions?: string[];
  };
  namespace?: string[];
};

const THREAD_STORAGE_KEY = "opendesign.langgraph.thread_id";
const CAPABILITY_STORAGE_PREFIX = "opendesign.thread.capabilities.";
const ASSISTANT_ID = import.meta.env.VITE_LANGGRAPH_ASSISTANT_ID || "agent";
const AGENT_SERVER_URL = import.meta.env.VITE_LANGGRAPH_API_URL || "http://127.0.0.1:2024";
const LANGGRAPH_USER_ID = import.meta.env.VITE_LANGGRAPH_USER_ID || "local-user";
const DEFAULT_CAPABILITIES: ThreadCapabilities = {
  web_search_enabled: false,
  dlubal_knowledge_enabled: false,
  rfem_mcp_enabled: false,
};

function loadStoredThreadId(): string | null {
  const value = window.localStorage.getItem(THREAD_STORAGE_KEY);
  return value && value.trim() ? value : null;
}

function isNotFoundError(error: unknown): boolean {
  const text = error instanceof Error ? error.message : String(error ?? "");
  return text.includes("404") || text.toLowerCase().includes("not found");
}

function messageText(message: BaseMessage): string {
  const content = message.content;
  if (typeof content === "string") {
    return content;
  }
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") {
          return part;
        }
        if (part && typeof part === "object" && "text" in part) {
          return String((part as { text?: unknown }).text ?? "");
        }
        return "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return String(content ?? "");
}

function isHumanMessage(message: BaseMessage): boolean {
  return HumanMessage.isInstance(message) || (message as { type?: string }).type === "human";
}

function isAiMessage(message: BaseMessage): boolean {
  return AIMessage.isInstance(message) || (message as { type?: string }).type === "ai";
}

function shortThreadId(threadId: string | null): string {
  if (!threadId) {
    return "新线程";
  }
  return threadId.length > 12 ? `${threadId.slice(0, 8)}...${threadId.slice(-4)}` : threadId;
}

function capabilityStorageKey(threadId: string | null): string {
  return `${CAPABILITY_STORAGE_PREFIX}${threadId ?? "draft"}`;
}

function loadCapabilities(threadId: string | null): ThreadCapabilities {
  const raw = window.localStorage.getItem(capabilityStorageKey(threadId));
  if (!raw) {
    return DEFAULT_CAPABILITIES;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<ThreadCapabilities>;
    return {
      web_search_enabled: Boolean(parsed.web_search_enabled),
      dlubal_knowledge_enabled: Boolean(parsed.dlubal_knowledge_enabled),
      rfem_mcp_enabled: Boolean(parsed.rfem_mcp_enabled),
    };
  } catch {
    return DEFAULT_CAPABILITIES;
  }
}

function saveCapabilities(threadId: string | null, capabilities: ThreadCapabilities): void {
  window.localStorage.setItem(capabilityStorageKey(threadId), JSON.stringify(capabilities));
}

function canEnableDlubal(status: KnowledgeStatus | null): boolean {
  return status?.status === "ready";
}

function sanitizeCapabilitiesForKnowledgeStatus(
  capabilities: ThreadCapabilities,
  status: KnowledgeStatus | null,
): ThreadCapabilities {
  if (status && !canEnableDlubal(status)) {
    return { ...capabilities, dlubal_knowledge_enabled: false };
  }
  return capabilities;
}

function dlubalStatusLabel(
  status: KnowledgeStatus | null,
  enabled: boolean,
  loading: boolean,
): string {
  if (loading) {
    return "检查中";
  }
  if (enabled) {
    return "已启用";
  }
  if (status && !canEnableDlubal(status)) {
    return "索引不可用";
  }
  return "未启用";
}

function messageTextFromUnknown(message: unknown): string {
  if (!message || typeof message !== "object") {
    return "";
  }
  const content = (message as { content?: unknown }).content;
  if (typeof content === "string") {
    return content;
  }
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") {
          return part;
        }
        if (part && typeof part === "object" && "text" in part) {
          return String((part as { text?: unknown }).text ?? "");
        }
        return "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return "";
}

function isUnknownHumanMessage(message: unknown): boolean {
  if (!message || typeof message !== "object") {
    return false;
  }
  const raw = message as { type?: string; role?: string };
  return raw.type === "human" || raw.type === "user" || raw.role === "human" || raw.role === "user";
}

function threadTitle(thread: ThreadSummary): string {
  const messages = Array.isArray(thread.values?.messages) ? thread.values.messages : [];
  const latestHuman = [...messages].reverse().find(isUnknownHumanMessage);
  const text = messageTextFromUnknown(latestHuman).trim();
  if (!text) {
    return shortThreadId(thread.thread_id);
  }
  return text.length > 34 ? `${text.slice(0, 34)}...` : text;
}

function formatThreadDate(value?: string): string {
  if (!value) {
    return "未更新";
  }
  return new Intl.DateTimeFormat(undefined, {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatToolValue(value: unknown): string {
  if (typeof value === "string") {
    return value;
  }
  try {
    return JSON.stringify(value ?? {}, null, 2);
  } catch {
    return String(value ?? "");
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function parseMaybeJson(value: unknown): unknown {
  if (typeof value !== "string") {
    return value;
  }
  try {
    return JSON.parse(value);
  } catch {
    return value;
  }
}

function stringValue(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function normalizeToolOutput(output: unknown): unknown {
  if (isRecord(output) && "content" in output) {
    return parseMaybeJson(output.content);
  }
  return parseMaybeJson(output);
}

function withoutVerboseFields(value: unknown): unknown {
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

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error ?? "工具调用失败");
}

function isMessageDerivedToolCall(toolCall: ToolCallView): toolCall is MessageDerivedToolCall {
  return (toolCall as { source?: unknown }).source === "message";
}

function initialToolCallSnapshot(toolCall: ToolCallView): ToolCallSnapshot {
  if (isMessageDerivedToolCall(toolCall)) {
    return {
      callId: toolCall.callId,
      name: toolCall.name,
      input: toolCall.input,
      output: toolCall.output,
      status: toolCall.status,
      error: toolCall.error,
      namespace: toolCall.namespace,
    };
  }

  return {
    callId: toolCall.callId,
    name: toolCall.name,
    input: toolCall.input,
    status: "running",
    namespace: toolCall.namespace,
  };
}

function useToolCallSnapshot(toolCall: ToolCallView): ToolCallSnapshot {
  const [snapshot, setSnapshot] = useState(() => initialToolCallSnapshot(toolCall));

  useEffect(() => {
    let cancelled = false;
    setSnapshot(initialToolCallSnapshot(toolCall));

    if (isMessageDerivedToolCall(toolCall)) {
      return () => {
        cancelled = true;
      };
    }

    void toolCall.output
      .then((output) => {
        if (!cancelled) {
          setSnapshot((current) => ({
            ...current,
            output: normalizeToolOutput(output),
          }));
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setSnapshot((current) => ({
            ...current,
            status: "error",
            error: errorMessage(error),
          }));
        }
      });

    void toolCall.status
      .then((status) => {
        if (!cancelled) {
          setSnapshot((current) => ({ ...current, status }));
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setSnapshot((current) => ({
            ...current,
            status: "error",
            error: errorMessage(error),
          }));
        }
      });

    void toolCall.error
      .then((error) => {
        if (!cancelled && error) {
          setSnapshot((current) => ({ ...current, status: "error", error }));
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setSnapshot((current) => ({
            ...current,
            status: "error",
            error: errorMessage(error),
          }));
        }
      });

    return () => {
      cancelled = true;
    };
  }, [toolCall]);

  return snapshot;
}

function parseDlubalToolSummary(toolCall: ToolCallSnapshot): DlubalToolSummary | null {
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

function truncateText(value: string, maxLength = 180): string {
  return value.length > maxLength ? `${value.slice(0, maxLength).trim()}...` : value;
}

function toolQuery(input: unknown, output: unknown): string | undefined {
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

function searchAnswer(output: unknown): string | undefined {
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

function searchResults(output: unknown): SearchResultSummary[] {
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

function isWebSearchTool(name: string): boolean {
  return /tavily|web.*search|search/i.test(name);
}

function ToolCallSummary({ snapshot }: { snapshot: ToolCallSnapshot }) {
  const query = toolQuery(snapshot.input, snapshot.output);
  const results = searchResults(snapshot.output);
  const answer = searchAnswer(snapshot.error ?? snapshot.output);

  if (isWebSearchTool(snapshot.name)) {
    return (
      <div className="tool-call-summary-card">
        {query ? (
          <div className="tool-call-summary-row">
            <span>查询</span>
            <strong>{query}</strong>
          </div>
        ) : null}
        {snapshot.status === "running" && !snapshot.output ? (
          <div className="tool-call-pending">正在检索网页结果</div>
        ) : null}
        {results.length > 0 ? (
          <ol className="tool-search-results">
            {results.slice(0, 4).map((result, index) => (
              <li key={`${result.url ?? result.title ?? "result"}-${index}`}>
                <div>
                  {result.title ? <strong>{result.title}</strong> : null}
                  {result.url ? <span>{result.url}</span> : null}
                </div>
                {result.content ? <p>{truncateText(result.content)}</p> : null}
              </li>
            ))}
          </ol>
        ) : null}
        {results.length === 0 && answer ? (
          <p className="tool-call-summary-answer">{answer}</p>
        ) : null}
        {snapshot.status === "finished" && results.length === 0 && snapshot.output && !answer ? (
          <p className="tool-call-summary-empty">工具已返回结果，但没有可摘要的网页条目。</p>
        ) : null}
      </div>
    );
  }

  return (
    <div className="tool-call-summary-card">
      {query ? (
        <div className="tool-call-summary-row">
          <span>输入</span>
          <strong>{query}</strong>
        </div>
      ) : null}
      {snapshot.status === "running" && !snapshot.output ? (
        <div className="tool-call-pending">等待工具输出</div>
      ) : null}
      {snapshot.output !== undefined || snapshot.error ? (
        <pre>{formatToolValue(withoutVerboseFields(snapshot.error ?? snapshot.output))}</pre>
      ) : null}
    </div>
  );
}

function toolStatusLabel(status: ToolCallStatus): string {
  if (status === "finished") {
    return "完成";
  }
  if (status === "error") {
    return "失败";
  }
  return "运行中";
}

function toolStatusClass(status: ToolCallStatus): string {
  if (status === "finished") {
    return "completed";
  }
  return status;
}

function messageRenderKey(message: BaseMessage, index: number): string {
  return message.id ?? `${(message as { type?: string }).type ?? "message"}-${index}`;
}

function toolCallKeys(toolCall: ToolCallView): string[] {
  return [toolCall.callId].filter((id): id is string => Boolean(id));
}

type RawMessageToolCall = {
  id?: unknown;
  callId?: unknown;
  name?: unknown;
  args?: unknown;
  function?: unknown;
};

function rawMessageToolCalls(message: BaseMessage): RawMessageToolCall[] {
  const raw = message as unknown;
  if (!isRecord(raw)) {
    return [];
  }
  const additionalKwargs = isRecord(raw.additional_kwargs) ? raw.additional_kwargs : {};
  const candidates = [raw.tool_calls, raw.toolCalls, additionalKwargs.tool_calls];
  return candidates
    .filter((value): value is unknown[] => Array.isArray(value))
    .flatMap((items) => items.filter(isRecord) as RawMessageToolCall[]);
}

function rawToolCallId(toolCall: RawMessageToolCall): string | undefined {
  return stringValue(toolCall.id) ?? stringValue(toolCall.callId);
}

function rawToolCallName(toolCall: RawMessageToolCall): string {
  if (stringValue(toolCall.name)) {
    return stringValue(toolCall.name) as string;
  }
  const functionCall = isRecord(toolCall.function) ? toolCall.function : {};
  return stringValue(functionCall.name) ?? "tool";
}

function rawToolCallInput(toolCall: RawMessageToolCall): unknown {
  const functionCall = isRecord(toolCall.function) ? toolCall.function : {};
  return parseMaybeJson(toolCall.args ?? functionCall.arguments ?? {});
}

function getMessageToolCallIds(message: BaseMessage): string[] {
  return rawMessageToolCalls(message)
    .map(rawToolCallId)
    .filter((id): id is string => Boolean(id));
}

function getToolMessageCallId(message: BaseMessage): string | undefined {
  const raw = message as unknown;
  if (!isRecord(raw)) {
    return undefined;
  }
  const additionalKwargs = isRecord(raw.additional_kwargs) ? raw.additional_kwargs : {};
  return (
    stringValue(raw.tool_call_id) ??
    stringValue(raw.toolCallId) ??
    stringValue(additionalKwargs.tool_call_id)
  );
}

function buildMessageDerivedToolCalls(
  message: BaseMessage,
  toolResultsById: Map<string, unknown>,
): MessageDerivedToolCall[] {
  return rawMessageToolCalls(message)
    .map((rawToolCall) => {
      const callId = rawToolCallId(rawToolCall);
      if (!callId) {
        return null;
      }
      const hasOutput = toolResultsById.has(callId);
      const toolCall: MessageDerivedToolCall = {
        source: "message" as const,
        name: rawToolCallName(rawToolCall),
        callId,
        namespace: [],
        input: rawToolCallInput(rawToolCall),
        output: hasOutput ? normalizeToolOutput(toolResultsById.get(callId)) : undefined,
        status: hasOutput ? "finished" as const : "running" as const,
      };
      return toolCall;
    })
    .filter((toolCall): toolCall is MessageDerivedToolCall => Boolean(toolCall));
}

function normalizeAgentTodos(value: unknown): AgentTodo[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const content = stringValue((item as { content?: unknown }).content);
      const status = stringValue((item as { status?: unknown }).status);
      if (!content || !status) {
        return null;
      }
      if (!["pending", "in_progress", "completed"].includes(status)) {
        return null;
      }
      return { content, status: status as AgentTodo["status"] };
    })
    .filter((item): item is AgentTodo => Boolean(item));
}

function todoStatusLabel(status: AgentTodo["status"]): string {
  if (status === "in_progress") {
    return "in progress";
  }
  return status;
}

const TASK_FILTERS: Array<{ key: AgentTaskFilter; label: string }> = [
  { key: "all", label: "全部" },
  { key: "pending", label: "待处理" },
  { key: "in_progress", label: "进行中" },
  { key: "completed", label: "已完成" },
  { key: "blocked", label: "阻塞" },
];

function normalizeAgentTasks(value: unknown): AgentTask[] {
  if (!Array.isArray(value)) {
    return [];
  }

  const tasks = value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const raw = item as {
        id?: unknown;
        subject?: unknown;
        description?: unknown;
        status?: unknown;
        owner?: unknown;
        blocked_by?: unknown;
        blockedBy?: unknown;
        created_at?: unknown;
        createdAt?: unknown;
        updated_at?: unknown;
        updatedAt?: unknown;
      };
      const id = stringValue(raw.id);
      const subject = stringValue(raw.subject);
      const status = stringValue(raw.status);
      if (!id || !subject || !status) {
        return null;
      }
      if (!["pending", "in_progress", "completed"].includes(status)) {
        return null;
      }

      const rawBlockedBy = Array.isArray(raw.blocked_by)
        ? raw.blocked_by
        : Array.isArray(raw.blockedBy)
          ? raw.blockedBy
          : [];
      const blockedBy = rawBlockedBy
        .map((dependencyId) => String(dependencyId ?? "").trim())
        .filter(Boolean);
      const owner = stringValue(raw.owner) ?? null;

      return {
        id,
        subject,
        description: stringValue(raw.description) ?? "",
        status: status as AgentTaskStatus,
        owner,
        blockedBy,
        createdAt: stringValue(raw.created_at) ?? stringValue(raw.createdAt),
        updatedAt: stringValue(raw.updated_at) ?? stringValue(raw.updatedAt),
        isBlocked: false,
      };
    })
    .filter((task): task is AgentTask => Boolean(task));

  const taskById = new Map(tasks.map((task) => [task.id, task]));
  return tasks.map((task) => ({
    ...task,
    isBlocked:
      task.status === "pending" &&
      task.blockedBy.some((dependencyId) => taskById.get(dependencyId)?.status !== "completed"),
  }));
}

function agentTaskVisualStatus(task: AgentTask): AgentTaskFilter {
  return task.isBlocked ? "blocked" : task.status;
}

function agentTaskStatusLabel(task: AgentTask): string {
  const visualStatus = agentTaskVisualStatus(task);
  if (visualStatus === "blocked") {
    return "阻塞";
  }
  if (visualStatus === "pending") {
    return "待处理";
  }
  if (visualStatus === "in_progress") {
    return "进行中";
  }
  return "已完成";
}

function agentTaskStats(tasks: AgentTask[]): Record<AgentTaskFilter, number> {
  return tasks.reduce<Record<AgentTaskFilter, number>>(
    (stats, task) => {
      stats.all += 1;
      stats[agentTaskVisualStatus(task)] += 1;
      return stats;
    },
    { all: 0, pending: 0, in_progress: 0, completed: 0, blocked: 0 },
  );
}

function agentTaskMatchesFilter(task: AgentTask, filter: AgentTaskFilter): boolean {
  return filter === "all" || agentTaskVisualStatus(task) === filter;
}

function agentTaskMatchesSearch(task: AgentTask, query: string): boolean {
  const cleanQuery = query.trim().toLowerCase();
  if (!cleanQuery) {
    return true;
  }
  return [
    task.id,
    task.subject,
    task.description,
    task.owner ?? "",
    ...task.blockedBy,
  ]
    .join(" ")
    .toLowerCase()
    .includes(cleanQuery);
}

function shortTaskId(taskId: string): string {
  return taskId.length > 18 ? `${taskId.slice(0, 8)}...${taskId.slice(-6)}` : taskId;
}

function TaskBoardAside({ tasks }: { tasks: AgentTask[] }) {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [activeFilter, setActiveFilter] = useState<AgentTaskFilter>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const stats = useMemo(() => agentTaskStats(tasks), [tasks]);
  const visibleTasks = useMemo(
    () =>
      tasks.filter(
        (task) =>
          agentTaskMatchesFilter(task, activeFilter) &&
          agentTaskMatchesSearch(task, searchQuery),
      ),
    [activeFilter, searchQuery, tasks],
  );

  return (
    <aside
      className={`task-board-aside ${isCollapsed ? "is-collapsed" : ""}`}
      aria-label="Persistent task board"
    >
      {isCollapsed ? (
        <div className="task-board-rail">
          <button
            type="button"
            className="task-board-icon-button"
            onClick={() => setIsCollapsed(false)}
            aria-label="展开任务看板"
            title="展开任务看板"
          >
            <PanelRightOpen size={16} />
          </button>
          <ListTodo size={17} aria-hidden="true" />
          <span>{stats.all}</span>
        </div>
      ) : (
        <div className="task-board-content" data-testid="task-board-content">
          <header className="task-board-header">
            <div className="task-board-title">
              <div className="task-board-title-icon">
                <ListTodo size={16} />
              </div>
              <div>
                <span>Persistent Tasks</span>
                <h2>任务看板</h2>
              </div>
            </div>
            <div className="task-board-header-actions">
              <span className="status-badge is-muted">{stats.all} tasks</span>
              <button
                type="button"
                className="task-board-icon-button"
                onClick={() => setIsCollapsed(true)}
                aria-label="折叠任务看板"
                title="折叠任务看板"
              >
                <PanelRightClose size={16} />
              </button>
            </div>
          </header>

          <div className="task-board-stats" aria-label="任务统计">
            <TaskBoardStat label="待处理" value={stats.pending} />
            <TaskBoardStat label="进行中" value={stats.in_progress} />
            <TaskBoardStat label="已完成" value={stats.completed} />
            <TaskBoardStat label="阻塞" value={stats.blocked} />
          </div>

          <label className="task-board-search">
            <Search size={14} aria-hidden="true" />
            <span className="task-board-sr-label">搜索任务</span>
            <input
              value={searchQuery}
              placeholder="搜索任务"
              aria-label="搜索任务"
              onChange={(event) => setSearchQuery(event.target.value)}
            />
          </label>

          <div className="task-board-filter" aria-label="任务状态筛选">
            {TASK_FILTERS.map((filter) => (
              <button
                key={filter.key}
                type="button"
                className={activeFilter === filter.key ? "is-active" : ""}
                aria-pressed={activeFilter === filter.key}
                onClick={() => setActiveFilter(filter.key)}
              >
                {filter.label}
              </button>
            ))}
          </div>

          <div className="task-board-list" aria-live="polite">
            {visibleTasks.length > 0 ? (
              visibleTasks.map((task) => <TaskBoardCard key={task.id} task={task} />)
            ) : (
              <div className="task-board-empty">
                {tasks.length === 0 ? "暂无持久任务" : "没有匹配的任务"}
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  );
}

function TaskBoardStat({ label, value }: { label: string; value: number }) {
  return (
    <div className="task-board-stat">
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  );
}

function TaskBoardCard({ task }: { task: AgentTask }) {
  const visualStatus = agentTaskVisualStatus(task);
  return (
    <article className={`task-board-card is-${visualStatus}`}>
      <header>
        <strong>{task.subject}</strong>
        <span className={`task-board-status is-${visualStatus}`}>
          {agentTaskStatusLabel(task)}
        </span>
      </header>
      {task.description ? <p>{task.description}</p> : null}
      <div className="task-board-card-meta">
        <span title={task.id}>ID {shortTaskId(task.id)}</span>
        <span>
          Owner <strong>{task.owner ?? "unassigned"}</strong>
        </span>
        <span>{formatThreadDate(task.updatedAt ?? task.createdAt)}</span>
      </div>
      {task.blockedBy.length > 0 ? (
        <div className="task-board-dependencies">
          <span>依赖</span>
          <div>
            {task.blockedBy.map((dependencyId) => (
              <span key={dependencyId}>{dependencyId}</span>
            ))}
          </div>
        </div>
      ) : null}
    </article>
  );
}

function ToolCallItem({ toolCall }: { toolCall: ToolCallView }) {
  const snapshot = useToolCallSnapshot(toolCall);
  const statusClass = toolStatusClass(snapshot.status);
  const label = toolStatusLabel(snapshot.status);
  const dlubalSummary = parseDlubalToolSummary(snapshot);
  const hasOutput = snapshot.output !== undefined || Boolean(snapshot.error);

  return (
    <li className={`run-timeline-item is-tool-${statusClass}`} data-testid="run-timeline-item">
      <span className="run-timeline-dot" aria-hidden="true" />
      <div className="run-timeline-title">
        <span>调用工具</span>
        <strong>{snapshot.name}</strong>
        <span className={`status-badge is-${statusClass}`}>{label}</span>
      </div>
      <div className="run-timeline-meta">
        <span>{snapshot.callId}</span>
        {snapshot.namespace && snapshot.namespace.length > 0 ? (
          <span>{snapshot.namespace.join(" / ")}</span>
        ) : null}
      </div>
      {dlubalSummary ? (
        <div className="dlubal-tool-summary" data-testid="dlubal-tool-summary">
          {dlubalSummary.query ? (
            <div>
              <span>Query</span>
              <strong>{dlubalSummary.query}</strong>
            </div>
          ) : null}
          {dlubalSummary.status ? (
            <div>
              <span>Status</span>
              <strong>{dlubalSummary.status}</strong>
            </div>
          ) : null}
          {dlubalSummary.citations.length > 0 ? (
            <div>
              <span>Sources</span>
              <ul>
                {dlubalSummary.citations.map((citation) => (
                  <li key={citation}>{citation}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {dlubalSummary.error ? (
            <div className="is-error">
              <span>Error</span>
              <strong>{dlubalSummary.error}</strong>
            </div>
          ) : null}
        </div>
      ) : null}
      {dlubalSummary ? null : <ToolCallSummary snapshot={snapshot} />}
      {hasOutput || snapshot.input !== undefined ? (
        <ToolCallRawData hasOutput={hasOutput} snapshot={snapshot} />
      ) : null}
    </li>
  );
}

function ToolCallList({ toolCalls, title = "工具调用" }: { toolCalls: ToolCallView[]; title?: string }) {
  if (toolCalls.length === 0) {
    return null;
  }

  return (
    <section className="run-timeline inline-tool-stack" data-testid="run-timeline">
      <header className="run-timeline-header">
        <div>
          <span>{title}</span>
          <strong>{toolCalls.length} calls</strong>
        </div>
      </header>
      <ol>
        {toolCalls.map((toolCall) => (
          <ToolCallItem key={toolCall.callId} toolCall={toolCall} />
        ))}
      </ol>
    </section>
  );
}

function ToolCallRawData({
  hasOutput,
  snapshot,
}: {
  hasOutput: boolean;
  snapshot: ToolCallSnapshot;
}) {
  const [open, setOpen] = useState(false);

  return (
    <details
      className="tool-call-raw"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary>原始数据</summary>
      {open ? (
        <div className="tool-call-io-grid">
          <section className="tool-call-io-panel">
            <header>
              <span>输入</span>
            </header>
            <pre>{formatToolValue(withoutVerboseFields(snapshot.input))}</pre>
          </section>
          <section
            className={`tool-call-io-panel ${!hasOutput && snapshot.status === "running" ? "is-streaming" : ""}`}
          >
            <header>
              <span>{snapshot.status === "error" ? "错误" : "输出"}</span>
            </header>
            {hasOutput ? (
              <pre>{formatToolValue(withoutVerboseFields(snapshot.error ?? snapshot.output))}</pre>
            ) : snapshot.status === "running" ? (
              <div className="tool-call-pending">等待工具输出</div>
            ) : (
              <pre>{formatToolValue("工具已完成，未返回可展示结果。")}</pre>
            )}
          </section>
        </div>
      ) : null}
    </details>
  );
}

type RunEventsProps = {
  activeInterrupt: InterruptView | undefined;
  activeRunId: string | null;
  agentTodos: AgentTodo[];
  approvalAllows: (decision: "approve" | "edit" | "reject") => boolean;
  approvalDraftArgs: string;
  approvalDraftError: string;
  isLoading: boolean;
  isRunCancelling: boolean;
  latestRunLabel: string;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
  onStopRun: () => void;
  streamError: unknown;
  submitError: string;
  toolCalls: ToolCallView[];
};

function InlineRunEvents({
  activeInterrupt,
  activeRunId,
  agentTodos,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  isLoading,
  isRunCancelling,
  latestRunLabel,
  onApprovalDraftChange,
  onRespondToApproval,
  onStopRun,
  streamError,
  submitError,
  toolCalls,
}: RunEventsProps) {
  const shouldRender =
    isLoading ||
    isRunCancelling ||
    Boolean(activeRunId) ||
    Boolean(streamError) ||
    Boolean(submitError) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    Boolean(activeInterrupt);

  if (!shouldRender) {
    return null;
  }

  return (
    <li
      className="assistant-message-row is-assistant is-run-events"
      data-testid="conversation-run-events"
    >
      <div className="assistant-message-avatar" aria-hidden="true">
        <Activity size={15} />
      </div>
      <article className="assistant-message run-events-message">
        <header className="assistant-message-header run-events-header">
          <span>运行状态</span>
          <div className="run-events-status">
            <span className={`status-badge ${isLoading ? "is-running" : "is-ready"}`}>
              {isLoading ? <Loader2 size={13} className="assistant-spin" /> : <CheckCircle2 size={13} />}
              {latestRunLabel}
            </span>
            <span className="status-badge is-muted">{toolCalls.length} tools</span>
            <button
              type="button"
              className="assistant-stop-button"
              onClick={onStopRun}
              disabled={!isLoading || !activeRunId || isRunCancelling}
              aria-label={isRunCancelling ? "正在停止" : "停止生成"}
              title={isRunCancelling ? "正在停止" : "停止生成"}
            >
              {isRunCancelling ? <Loader2 size={13} className="assistant-spin" /> : <Square size={13} />}
            </button>
          </div>
        </header>

        <div className="run-events-stack">
          {streamError ? (
            <div className="chat-runtime-error" role="alert">{String(streamError)}</div>
          ) : null}
          {submitError ? <div className="chat-runtime-error" role="alert">{submitError}</div> : null}

          {agentTodos.length > 0 ? (
            <section className="agent-todo-list" data-testid="agent-todo-list">
              <header className="agent-todo-header">
                <div>
                  <span>Planning</span>
                  <strong>Current Plan</strong>
                </div>
                <span className="status-badge is-muted">{agentTodos.length} tasks</span>
              </header>
              <ol>
                {agentTodos.map((todo, index) => (
                  <li key={`${todo.status}-${todo.content}-${index}`} className={`is-${todo.status}`}>
                    <span className="agent-todo-marker" aria-hidden="true" />
                    <span className="agent-todo-content">{todo.content}</span>
                    <span className={`status-badge is-${todo.status.replace("_", "-")}`}>
                      {todoStatusLabel(todo.status)}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          ) : null}

          {activeInterrupt ? (
            <section className="approval-card" data-testid="rfem-approval-card">
              <div className="approval-card-icon">
                <ShieldAlert size={16} />
              </div>
              <div className="approval-card-body">
                <h3>RFEM 高风险确认</h3>
                <p>{activeInterrupt.value?.message ?? "工具调用需要确认后继续。"}</p>
                <div className="approval-card-meta">
                  {activeInterrupt.value?.tool_name ?? "rfem_tool"} ·{" "}
                  {activeInterrupt.value?.risk_level ?? "high"}
                </div>
                <details>
                  <summary>参数</summary>
                  <pre>{formatToolValue(activeInterrupt.value?.args)}</pre>
                </details>
                {approvalAllows("edit") ? (
                  <label className="approval-edit-field">
                    <span>编辑参数</span>
                    <textarea
                      value={approvalDraftArgs}
                      rows={5}
                      spellCheck={false}
                      onChange={(event) => onApprovalDraftChange(event.target.value)}
                    />
                  </label>
                ) : null}
                {approvalDraftError ? (
                  <div className="approval-error" role="alert">{approvalDraftError}</div>
                ) : null}
                <div className="approval-actions">
                  {approvalAllows("approve") ? (
                    <button type="button" className="approval-approve" onClick={() => onRespondToApproval("approve")}>
                      批准
                    </button>
                  ) : null}
                  {approvalAllows("edit") ? (
                    <button type="button" className="approval-edit" onClick={() => onRespondToApproval("edit")}>
                      编辑后批准
                    </button>
                  ) : null}
                  {approvalAllows("reject") ? (
                    <button type="button" className="approval-reject" onClick={() => onRespondToApproval("reject")}>
                      拒绝
                    </button>
                  ) : null}
                </div>
              </div>
            </section>
          ) : null}

          <ToolCallList toolCalls={toolCalls} />
        </div>
      </article>
    </li>
  );
}

export function ChatLayout() {
  const [threadId, setThreadId] = useState<string | null>(() => loadStoredThreadId());
  const [capabilities, setCapabilities] = useState<ThreadCapabilities>(() =>
    loadCapabilities(loadStoredThreadId()),
  );
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [isThreadListLoading, setIsThreadListLoading] = useState(false);
  const [threadListError, setThreadListError] = useState("");
  const [draft, setDraft] = useState("");
  const [optimisticUserMessage, setOptimisticUserMessage] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [knowledgeStatus, setKnowledgeStatus] = useState<KnowledgeStatus | null>(null);
  const [isKnowledgeStatusLoading, setIsKnowledgeStatusLoading] = useState(false);
  const [knowledgeStatusMessage, setKnowledgeStatusMessage] = useState("");
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [isRunCancelling, setIsRunCancelling] = useState(false);
  const [approvalDraftArgs, setApprovalDraftArgs] = useState("");
  const [approvalDraftError, setApprovalDraftError] = useState("");
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const capabilitiesRef = useRef(capabilities);
  const capabilityRevisionRef = useRef(0);
  const knowledgeStatusRef = useRef<KnowledgeStatus | null>(knowledgeStatus);

  const stream = useStream<AgentState>({
    apiUrl: AGENT_SERVER_URL,
    assistantId: ASSISTANT_ID,
    transport: "sse",
    threadId,
    initialValues: { messages: [], ...DEFAULT_CAPABILITIES },
    onThreadId: (nextThreadId) => {
      window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
      setThreadId(nextThreadId);
      saveCapabilities(nextThreadId, capabilitiesRef.current);
      void persistThreadCapabilities(nextThreadId, capabilitiesRef.current).catch((error) => {
        const message = error instanceof Error ? error.message : "保存会话能力失败";
        setSubmitError(message);
      });
    },
    onCreated: (run) => {
      setActiveRunId(run.run_id);
    },
  });

  const messages = stream.messages as BaseMessage[];
  const toolCalls = stream.toolCalls;
  const interrupts = ((stream as unknown as { interrupts?: InterruptView[] }).interrupts ?? []);
  const activeInterrupt = ((stream as unknown as { interrupt?: InterruptView }).interrupt ?? interrupts[0]);
  const streamValues = (
    (stream as unknown as { values?: AgentState }).values ?? { messages: [] }
  ) as AgentState;
  const agentTodos = normalizeAgentTodos(streamValues.agent_todos);
  const agentTasks = normalizeAgentTasks(streamValues.agent_tasks);
  const activeThreadId = stream.threadId ?? threadId;
  const activeThreadIdRef = useRef<string | null>(activeThreadId);
  const visibleMessages = useMemo(() => {
    const optimisticText = optimisticUserMessage.trim();
    if (
      !optimisticText ||
      messages.some((message) => isHumanMessage(message) && messageText(message).trim() === optimisticText)
    ) {
      return messages;
    }
    return [
      ...messages,
      new HumanMessage({
        content: optimisticText,
        id: "optimistic-user-message",
      }),
    ];
  }, [messages, optimisticUserMessage]);

  const refreshThreads = useCallback(async (): Promise<void> => {
    setIsThreadListLoading(true);
    setThreadListError("");
    try {
      const nextThreads = await stream.client.threads.search<AgentState>({
        limit: 24,
        sortBy: "updated_at",
        sortOrder: "desc",
      });
      setThreads(nextThreads as ThreadSummary[]);
    } catch (error) {
      const message = error instanceof Error ? error.message : "无法加载历史会话";
      setThreadListError(message);
    } finally {
      setIsThreadListLoading(false);
    }
  }, [stream.client]);

  const latestRunLabel = useMemo(() => {
    if (isRunCancelling) {
      return "正在停止";
    }
    if (stream.isLoading) {
      return "流式生成中";
    }
    if (stream.error) {
      return "运行异常";
    }
    return "空闲";
  }, [isRunCancelling, stream.error, stream.isLoading]);

  const hasRunActivity =
    stream.isLoading ||
    isRunCancelling ||
    Boolean(activeRunId) ||
    Boolean(stream.error) ||
    Boolean(submitError) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    Boolean(activeInterrupt);

  const toolCallGroups = useMemo(() => {
    const assignedToolCallIds = new Set<string>();
    const byMessageKey = new Map<string, ToolCallView[]>();
    const toolResultsById = new Map<string, unknown>();

    messages.forEach((message) => {
      const callId = getToolMessageCallId(message);
      if (callId) {
        toolResultsById.set(callId, message.content);
      }
    });

    messages.forEach((message, index) => {
      const messageToolCallIds = new Set(getMessageToolCallIds(message));
      if (messageToolCallIds.size === 0) {
        return;
      }

      const matchingToolCalls = toolCalls.filter((toolCall) =>
        toolCallKeys(toolCall).some((id) => messageToolCallIds.has(id)),
      );
      const officialCallIds = new Set(matchingToolCalls.map((toolCall) => toolCall.callId));
      const derivedToolCalls = buildMessageDerivedToolCalls(message, toolResultsById)
        .filter((toolCall) => !officialCallIds.has(toolCall.callId));
      const messageToolCalls = [...matchingToolCalls, ...derivedToolCalls];

      if (messageToolCalls.length === 0) {
        return;
      }

      byMessageKey.set(messageRenderKey(message, index), messageToolCalls);
      messageToolCalls.forEach((toolCall) => {
        toolCallKeys(toolCall).forEach((id) => assignedToolCallIds.add(id));
      });
    });

    return {
      byMessageKey,
      unassigned: toolCalls.filter(
        (toolCall) => !toolCallKeys(toolCall).some((id) => assignedToolCallIds.has(id)),
      ),
    };
  }, [messages, toolCalls]);

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
  }, [visibleMessages, stream.isLoading, hasRunActivity]);

  useEffect(() => {
    const optimisticText = optimisticUserMessage.trim();
    if (
      optimisticText &&
      messages.some((message) => isHumanMessage(message) && messageText(message).trim() === optimisticText)
    ) {
      setOptimisticUserMessage("");
    }
  }, [messages, optimisticUserMessage]);

  useEffect(() => {
    capabilitiesRef.current = capabilities;
  }, [capabilities]);

  useEffect(() => {
    activeThreadIdRef.current = activeThreadId;
  }, [activeThreadId]);

  async function commitCapabilities(
    next: ThreadCapabilities,
    nextThreadId: string | null = activeThreadIdRef.current,
  ): Promise<void> {
    capabilityRevisionRef.current += 1;
    capabilitiesRef.current = next;
    setCapabilities(next);
    saveCapabilities(nextThreadId, next);

    if (!nextThreadId) {
      return;
    }

    try {
      await persistThreadCapabilities(nextThreadId, next);
    } catch (error) {
      const message = error instanceof Error ? error.message : "保存会话能力失败";
      setSubmitError(message);
    }
  }

  useEffect(() => {
    let cancelled = false;
    setIsKnowledgeStatusLoading(true);
    void fetchKnowledgeStatus()
      .then((status) => {
        if (!cancelled) {
          knowledgeStatusRef.current = status;
          setKnowledgeStatus(status);
          if (!canEnableDlubal(status) && capabilitiesRef.current.dlubal_knowledge_enabled) {
            void commitCapabilities({
              ...capabilitiesRef.current,
              dlubal_knowledge_enabled: false,
            });
          }
        }
      })
      .catch(() => {
        if (!cancelled) {
          knowledgeStatusRef.current = null;
          setKnowledgeStatus(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsKnowledgeStatusLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    void refreshThreads();
  }, [activeThreadId, refreshThreads, stream.isLoading]);

  useEffect(() => {
    if (!isNotFoundError(stream.error)) {
      return;
    }
    window.localStorage.removeItem(THREAD_STORAGE_KEY);
    setThreadId(null);
    setSubmitError("");
  }, [stream.error]);

  useEffect(() => {
    if (stream.isLoading) {
      return;
    }
    setActiveRunId(null);
    setIsRunCancelling(false);
  }, [stream.isLoading]);

  useEffect(() => {
    setApprovalDraftArgs(formatToolValue(activeInterrupt?.value?.args));
    setApprovalDraftError("");
  }, [activeInterrupt]);

  useEffect(() => {
    const next = loadCapabilities(activeThreadId);
    capabilitiesRef.current = next;
    setCapabilities(next);

    if (!activeThreadId) {
      return;
    }

    let cancelled = false;
    const restoreRevision = capabilityRevisionRef.current;
    void fetchThreadCapabilities(activeThreadId)
      .then((persistedCapabilities) => {
        if (
          cancelled ||
          activeThreadIdRef.current !== activeThreadId ||
          capabilityRevisionRef.current !== restoreRevision
        ) {
          return;
        }
        const next = sanitizeCapabilitiesForKnowledgeStatus(
          persistedCapabilities,
          knowledgeStatusRef.current,
        );
        capabilitiesRef.current = next;
        setCapabilities(next);
        saveCapabilities(activeThreadId, next);
      })
      .catch(() => {
        // Local draft/thread capabilities remain usable when the admin API is unavailable.
      });

    return () => {
      cancelled = true;
    };
  }, [activeThreadId]);

  async function updateCapability(key: keyof ThreadCapabilities): Promise<void> {
    setSubmitError("");
    setKnowledgeStatusMessage("");

    if (key === "dlubal_knowledge_enabled" && !capabilitiesRef.current.dlubal_knowledge_enabled) {
      setIsKnowledgeStatusLoading(true);
      try {
        const status = await fetchKnowledgeStatus();
        knowledgeStatusRef.current = status;
        setKnowledgeStatus(status);
        if (!canEnableDlubal(status)) {
          setKnowledgeStatusMessage("索引不可用");
          if (capabilitiesRef.current.dlubal_knowledge_enabled) {
            await commitCapabilities({
              ...capabilitiesRef.current,
              dlubal_knowledge_enabled: false,
            });
          }
          return;
        }
      } catch (error) {
        const message = error instanceof Error ? error.message : "索引不可用";
        setKnowledgeStatusMessage(message || "索引不可用");
        return;
      } finally {
        setIsKnowledgeStatusLoading(false);
      }
    }

    const current = capabilitiesRef.current;
    const next = { ...current, [key]: !current[key] };
    await commitCapabilities(next);
  }

  async function submitMessage(): Promise<void> {
    const content = draft.trim();
    if (!content || stream.isLoading) {
      return;
    }

    setDraft("");
    setOptimisticUserMessage(content);
    setSubmitError("");
    setActiveRunId(null);
    try {
      await (stream.submit as (values: unknown, options?: unknown) => Promise<void>)(
        {
          messages: [{ type: "human", content }],
          ...capabilitiesRef.current,
        },
        {
          multitaskStrategy: "enqueue",
          context: { user_id: LANGGRAPH_USER_ID },
        },
      );
    } catch (error) {
      setOptimisticUserMessage("");
      const message = error instanceof Error ? error.message : "提交失败";
      setSubmitError(message);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    void submitMessage();
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }
    event.preventDefault();
    void submitMessage();
  }

  function startNewThread(): void {
    window.localStorage.removeItem(THREAD_STORAGE_KEY);
    const nextCapabilities = loadCapabilities(null);
    capabilitiesRef.current = nextCapabilities;
    setThreadId(null);
    setCapabilities(nextCapabilities);
    setDraft("");
    setOptimisticUserMessage("");
    setSubmitError("");
  }

  async function stopRun(): Promise<void> {
    if (!stream.isLoading || isRunCancelling) {
      return;
    }
    if (!activeThreadId || !activeRunId) {
      setSubmitError("当前运行还在创建中，暂时无法取消，请稍后重试。");
      return;
    }

    setSubmitError("");
    setIsRunCancelling(true);
    try {
      await stream.client.runs.cancel(activeThreadId, activeRunId, true, "interrupt");
      setActiveRunId(null);
    } catch (error) {
      const message = error instanceof Error ? error.message : "取消运行失败";
      setSubmitError(message);
      setIsRunCancelling(false);
    }
  }

  function switchThread(nextThreadId: string): void {
    if (nextThreadId === activeThreadId) {
      return;
    }
    if (stream.isLoading) {
      void stream.stop();
    }
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
    const nextCapabilities = loadCapabilities(nextThreadId);
    capabilitiesRef.current = nextCapabilities;
    setThreadId(nextThreadId);
    setCapabilities(nextCapabilities);
    setDraft("");
    setOptimisticUserMessage("");
    setSubmitError("");
  }

  function approvalAllows(decision: "approve" | "edit" | "reject"): boolean {
    const allowed = activeInterrupt?.value?.allowed_decisions;
    return !Array.isArray(allowed) || allowed.includes(decision);
  }

  async function respondToApproval(type: "approve" | "edit" | "reject"): Promise<void> {
    if (!activeInterrupt) {
      return;
    }
    const target = activeInterrupt.id
      ? { interruptId: activeInterrupt.id, namespace: activeInterrupt.namespace }
      : undefined;
    let response: { type: "approve" | "edit" | "reject"; args?: unknown } = { type };
    if (type === "edit") {
      try {
        const editedArgs = JSON.parse(approvalDraftArgs);
        if (!editedArgs || typeof editedArgs !== "object" || Array.isArray(editedArgs)) {
          setApprovalDraftError("参数必须是 JSON object。");
          return;
        }
        response = { type, args: editedArgs };
      } catch {
        setApprovalDraftError("参数 JSON 无法解析。");
        return;
      }
    }
    setApprovalDraftError("");
    try {
      await (stream.respond as (response: unknown, target?: unknown) => Promise<void>)(
        response,
        target,
      );
    } catch (error) {
      const message = error instanceof Error ? error.message : "提交确认失败";
      setSubmitError(message);
    }
  }

  return (
    <section className="langgraph-chat-layout" aria-label="OpenDesign Workbench">
      <aside className="chat-sider" aria-label="Session controls">
        <div className="sider-header">
          <div className="sider-brand">
            <div className="sider-brand-mark">OD</div>
            <div>
              <strong>OpenDesign</strong>
              <span>local agent workbench</span>
            </div>
          </div>
          <button type="button" className="new-chat-btn" onClick={startNewThread}>
            <Plus size={16} />
            <span>新聊天</span>
          </button>
        </div>
        <div className="sider-content">
          <div className="sider-section-title">Agent Server</div>
          <div className="thread-summary is-active">
            <div>Assistant</div>
            <span>{ASSISTANT_ID}</span>
          </div>
          <div className="thread-summary">
            <div>Thread</div>
            <span>{shortThreadId(activeThreadId)}</span>
          </div>

          <div className="sider-section-heading">
            <div className="sider-section-title">
              <History size={13} />
              <span>历史会话</span>
            </div>
            <button
              type="button"
              className="sider-icon-btn"
              onClick={() => void refreshThreads()}
              disabled={isThreadListLoading}
              aria-label="刷新历史会话"
              title="刷新历史会话"
            >
              <RefreshCw size={14} className={isThreadListLoading ? "assistant-spin" : ""} />
            </button>
          </div>
          <div className="thread-list" data-testid="thread-history-list">
            {threads.map((thread) => (
              <button
                type="button"
                key={thread.thread_id}
                className={`thread-summary thread-history-item ${
                  thread.thread_id === activeThreadId ? "is-active" : ""
                }`}
                onClick={() => switchThread(thread.thread_id)}
              >
                <div>{threadTitle(thread)}</div>
                <span>
                  {formatThreadDate(thread.state_updated_at ?? thread.updated_at)} · {thread.status ?? "idle"}
                </span>
              </button>
            ))}
            {threads.length === 0 && !isThreadListLoading ? (
              <div className="thread-list-empty">暂无历史会话</div>
            ) : null}
            {threadListError ? <div className="thread-list-error">{threadListError}</div> : null}
          </div>
        </div>
      </aside>

      <main className="chat-main-content" aria-label="Conversation workspace">
        <header className="chat-header">
          <div className="chat-header-title">
            <PanelLeft size={18} />
            <div>
              <span>Workbench</span>
              <h1>OpenDesign Agent</h1>
            </div>
          </div>
          <div className="chat-header-status" aria-live="polite">
            <div className={`status-badge ${stream.isLoading ? "is-running" : "is-ready"}`}>
              {stream.isLoading ? <Loader2 size={13} className="assistant-spin" /> : <CheckCircle2 size={13} />}
              <span>{stream.isLoading ? "streaming" : "ready"}</span>
            </div>
            <div className="chat-header-id">{shortThreadId(activeThreadId)}</div>
          </div>
        </header>

        <div className="assistant-thread-body">
          <section className="assistant-thread-main">
            <div className="assistant-thread-scroll" ref={scrollRef}>
              <div className="conversation-canvas" data-testid="conversation-canvas">
                {visibleMessages.length === 0 && !hasRunActivity ? (
                  <div className="assistant-empty-state">
                    <div className="assistant-empty-mark">OD</div>
                    <h2>OpenDesign Agent</h2>
                    <p>工程分析、设计推演和技术问答。</p>
                  </div>
                ) : null}

                <ul className="assistant-message-list" data-testid="conversation-message-list">
                  {visibleMessages.map((message, index) => {
                    const isUser = isHumanMessage(message);
                    const isAssistant = isAiMessage(message);
                    if (!isUser && !isAssistant) {
                      return null;
                    }
                    const messageKey = messageRenderKey(message, index);
                    const messageToolCalls = toolCallGroups.byMessageKey.get(messageKey) ?? [];
                    const content = messageText(message);
                    if (isAssistant && !content.trim() && messageToolCalls.length === 0) {
                      return null;
                    }
                    return (
                      <li
                        key={messageKey}
                        className={`assistant-message-row ${isUser ? "is-user" : "is-assistant"}`}
                        data-testid="conversation-message-item"
                      >
                        <div className="assistant-message-avatar">{isUser ? "你" : "AI"}</div>
                        <article className="assistant-message">
                          <header className="assistant-message-header">
                            <span>{isUser ? "你" : "OpenDesign"}</span>
                          </header>
                          {content.trim() ? (
                            <div className="assistant-message-content">
                              <MarkdownMessage content={content} />
                            </div>
                          ) : null}
                          {isAssistant ? <ToolCallList toolCalls={messageToolCalls} /> : null}
                        </article>
                      </li>
                    );
                  })}
                <InlineRunEvents
                  activeInterrupt={activeInterrupt}
                  activeRunId={activeRunId}
                  agentTodos={agentTodos}
                    approvalAllows={approvalAllows}
                    approvalDraftArgs={approvalDraftArgs}
                    approvalDraftError={approvalDraftError}
                    isLoading={stream.isLoading}
                    isRunCancelling={isRunCancelling}
                    latestRunLabel={latestRunLabel}
                    onApprovalDraftChange={setApprovalDraftArgs}
                    onRespondToApproval={(type) => void respondToApproval(type)}
                    onStopRun={() => void stopRun()}
                    streamError={stream.error}
                    submitError={submitError}
                    toolCalls={toolCallGroups.unassigned}
                  />
                </ul>
              </div>
            </div>
          </section>
        </div>

        <form className="assistant-composer" data-testid="composer-shell" onSubmit={onSubmit}>
          <div className="assistant-composer-box">
            <textarea
              data-testid="conversation-input"
              value={draft}
              rows={1}
              onKeyDown={onKeyDown}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="输入追问内容"
            />
            <button
              className="assistant-send-button"
              data-testid="conversation-send"
              type="submit"
              disabled={stream.isLoading || !draft.trim()}
              aria-label={stream.isLoading ? "生成中" : "发送"}
              title={stream.isLoading ? "生成中" : "发送"}
            >
              {stream.isLoading ? <Loader2 size={17} className="assistant-spin" /> : <SendHorizontal size={17} />}
            </button>
          </div>
          <div className="assistant-composer-tools" aria-label="输入工具" data-testid="thread-capability-controls">
            <button
              type="button"
              className={`composer-tool-toggle ${capabilities.web_search_enabled ? "is-enabled" : ""}`}
              onClick={() => void updateCapability("web_search_enabled")}
              aria-label="联网搜索"
              aria-pressed={capabilities.web_search_enabled}
              title="联网搜索"
            >
              <Globe2 size={15} />
              <span>联网搜索</span>
            </button>
            <button
              type="button"
              className={`composer-tool-toggle ${capabilities.dlubal_knowledge_enabled ? "is-enabled" : ""}`}
              onClick={() => void updateCapability("dlubal_knowledge_enabled")}
              aria-label="Dlubal 知识库"
              aria-pressed={capabilities.dlubal_knowledge_enabled}
              title="Dlubal 知识库"
            >
              <BookOpen size={15} />
              <span>Dlubal 知识库</span>
              <strong>
                {dlubalStatusLabel(
                  knowledgeStatus,
                  capabilities.dlubal_knowledge_enabled,
                  isKnowledgeStatusLoading,
                )}
              </strong>
            </button>
            <button
              type="button"
              className={`composer-tool-toggle ${capabilities.rfem_mcp_enabled ? "is-enabled" : ""}`}
              onClick={() => void updateCapability("rfem_mcp_enabled")}
              aria-label="连接 RFEM"
              aria-pressed={capabilities.rfem_mcp_enabled}
              title="连接 RFEM"
            >
              <Cable size={15} />
              <span>连接 RFEM</span>
              <strong>{capabilities.rfem_mcp_enabled ? "已连接" : "未连接"}</strong>
            </button>
          </div>
          {knowledgeStatusMessage ? (
            <div className="composer-tool-warning" role="alert">{knowledgeStatusMessage}</div>
          ) : null}
        </form>
      </main>

      <TaskBoardAside tasks={agentTasks} />
    </section>
  );
}
