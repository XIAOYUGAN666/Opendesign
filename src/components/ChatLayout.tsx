import { FormEvent, KeyboardEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { BaseMessage } from "@langchain/core/messages";
import { AIMessage, HumanMessage } from "@langchain/core/messages";
import { useStream } from "@langchain/react";
import {
  Activity,
  BookOpen,
  Cable,
  CheckCircle2,
  Globe2,
  History,
  Loader2,
  PanelLeft,
  Plus,
  RefreshCw,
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
};

type ToolCallView = {
  id: string;
  call?: {
    name?: string;
    args?: unknown;
    id?: string;
  };
  result?: {
    content?: unknown;
    status?: string;
  };
  state?: "pending" | "completed" | "error";
};

type DlubalToolSummary = {
  status?: string;
  query?: string;
  citations: string[];
  error?: string | null;
};

type AgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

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
  return JSON.stringify(value ?? {}, null, 2);
}

function parseToolResultContent(content: unknown): unknown {
  if (typeof content !== "string") {
    return content;
  }
  try {
    return JSON.parse(content);
  } catch {
    return null;
  }
}

function stringValue(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function parseDlubalToolSummary(toolCall: ToolCallView): DlubalToolSummary | null {
  if (toolCall.call?.name !== "search_dlubal_knowledge") {
    return null;
  }

  const args = toolCall.call.args && typeof toolCall.call.args === "object"
    ? toolCall.call.args as { query?: unknown }
    : {};
  const content = parseToolResultContent(toolCall.result?.content);
  const result = content && typeof content === "object"
    ? content as { status?: unknown; query?: unknown; hits?: unknown; error?: unknown }
    : {};
  const hits = Array.isArray(result.hits) ? result.hits : [];
  const citations = hits
    .map((hit) => {
      if (!hit || typeof hit !== "object") {
        return null;
      }
      const citation = stringValue((hit as { citation?: unknown }).citation);
      const title = stringValue((hit as { title?: unknown }).title);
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

function toolStatusLabel(status: ToolCallView["state"]): string {
  if (status === "completed") {
    return "succeeded";
  }
  if (status === "error") {
    return "failed";
  }
  return "running";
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

function ToolCallItem({ toolCall }: { toolCall: ToolCallView }) {
  const status = toolCall.state ?? "pending";
  const label = toolStatusLabel(status);
  const dlubalSummary = parseDlubalToolSummary(toolCall);

  return (
    <li className={`run-timeline-item is-tool-${status}`} data-testid="run-timeline-item">
      <span className="run-timeline-dot" aria-hidden="true" />
      <div className="run-timeline-title">
        <span>调用工具: {toolCall.call?.name ?? "tool"}</span>
        <span className={`status-badge is-${status}`}>{label}</span>
      </div>
      <div className="run-timeline-meta">
        <span>{toolCall.call?.id ?? toolCall.id}</span>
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
      <details open={status !== "completed"}>
        <summary>参数</summary>
        <pre>{formatToolValue(toolCall.call?.args)}</pre>
      </details>
      {toolCall.result ? (
        <details>
          <summary>结果</summary>
          <pre>{formatToolValue(toolCall.result.content)}</pre>
        </details>
      ) : null}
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
  const toolCalls = ((stream as unknown as { toolCalls?: ToolCallView[] }).toolCalls ?? []);
  const interrupts = ((stream as unknown as { interrupts?: InterruptView[] }).interrupts ?? []);
  const activeInterrupt = ((stream as unknown as { interrupt?: InterruptView }).interrupt ?? interrupts[0]);
  const streamValues = (
    (stream as unknown as { values?: AgentState }).values ?? { messages: [] }
  ) as AgentState;
  const agentTodos = normalizeAgentTodos(streamValues.agent_todos);
  const activeThreadId = stream.threadId ?? threadId;
  const activeThreadIdRef = useRef<string | null>(activeThreadId);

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

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
  }, [messages, stream.isLoading]);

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
    setThreadId(null);
    setCapabilities(loadCapabilities(null));
    setDraft("");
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
    setThreadId(nextThreadId);
    setCapabilities(loadCapabilities(nextThreadId));
    setDraft("");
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
              {messages.length === 0 ? (
                <div className="assistant-empty-state">
                  <div className="assistant-empty-mark">OD</div>
                  <h2>OpenDesign Agent</h2>
                  <p>工程分析、设计推演和技术问答。</p>
                </div>
              ) : null}

              <ul className="assistant-message-list" data-testid="conversation-message-list">
                {messages.map((message, index) => {
                  const isUser = isHumanMessage(message);
                  const isAssistant = isAiMessage(message);
                  if (!isUser && !isAssistant) {
                    return null;
                  }
                  return (
                    <li
                      key={message.id ?? `${(message as { type?: string }).type ?? "message"}-${index}`}
                      className={`assistant-message-row ${isUser ? "is-user" : "is-assistant"}`}
                      data-testid="conversation-message-item"
                    >
                      <div className="assistant-message-avatar">{isUser ? "你" : "AI"}</div>
                      <article className="assistant-message">
                        <header className="assistant-message-header">
                          <span>{isUser ? "你" : "OpenDesign"}</span>
                        </header>
                        <div className="assistant-message-content">
                          <MarkdownMessage content={messageText(message)} />
                        </div>
                      </article>
                    </li>
                  );
                })}
              </ul>
            </div>
          </section>

          <aside className="assistant-inspector" aria-label="Run inspector">
            <div className="assistant-inspector-header">
              <div>
                <span>Run Inspector</span>
                <h2>运行状态</h2>
                <p>{latestRunLabel}</p>
              </div>
              <div className={`assistant-ws-pill ${stream.isLoading ? "is-connected" : ""}`}>
                {stream.isLoading ? <Loader2 size={13} className="assistant-spin" /> : <CheckCircle2 size={13} />}
                <span>{stream.isLoading ? "streaming" : "ready"}</span>
              </div>
            </div>
            <div className="event-streaming-note">
              <span>Event streaming</span>
              <strong>{interrupts.length > 0 ? "等待确认" : "typed projections"}</strong>
            </div>

            <section className="assistant-run-card" data-testid="assistant-run-card">
              <div className="assistant-run-card-icon">
                {stream.isLoading ? <Loader2 size={16} className="assistant-spin" /> : <Activity size={15} />}
              </div>
              <div>
                <div className="assistant-run-card-title">
                  {latestRunLabel}
                  <span className="status-badge is-muted">{toolCalls.length} tools</span>
                </div>
                <div className="assistant-run-card-meta">{activeThreadId ?? "waiting for thread"}</div>
                {activeRunId ? <div className="assistant-run-card-meta">run {shortThreadId(activeRunId)}</div> : null}
              </div>
              <button
                type="button"
                className="assistant-stop-button"
                onClick={() => void stopRun()}
                disabled={!stream.isLoading || !activeRunId || isRunCancelling}
                aria-label={isRunCancelling ? "正在停止" : "停止生成"}
                title={isRunCancelling ? "正在停止" : "停止生成"}
              >
                {isRunCancelling ? <Loader2 size={13} className="assistant-spin" /> : <Square size={13} />}
              </button>
            </section>

            {stream.error ? (
              <div className="chat-runtime-error" role="alert">{String(stream.error)}</div>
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
                        onChange={(event) => setApprovalDraftArgs(event.target.value)}
                      />
                    </label>
                  ) : null}
                  {approvalDraftError ? (
                    <div className="approval-error" role="alert">{approvalDraftError}</div>
                  ) : null}
                  <div className="approval-actions">
                    {approvalAllows("approve") ? (
                      <button type="button" className="approval-approve" onClick={() => void respondToApproval("approve")}>
                        批准
                      </button>
                    ) : null}
                    {approvalAllows("edit") ? (
                      <button type="button" className="approval-edit" onClick={() => void respondToApproval("edit")}>
                        编辑后批准
                      </button>
                    ) : null}
                    {approvalAllows("reject") ? (
                      <button type="button" className="approval-reject" onClick={() => void respondToApproval("reject")}>
                        拒绝
                      </button>
                    ) : null}
                  </div>
                </div>
              </section>
            ) : null}

            <section className="run-timeline" data-testid="run-timeline">
              <header className="run-timeline-header">
                <div>
                  <span>Tool Timeline</span>
                  <strong>{toolCalls.length} calls</strong>
                </div>
              </header>
              {toolCalls.length > 0 ? (
                <ol>
                  {toolCalls.map((toolCall) => (
                    <ToolCallItem key={toolCall.id} toolCall={toolCall} />
                  ))}
                </ol>
              ) : (
                <div className="assistant-inspector-empty">暂无工具调用</div>
              )}
            </section>
          </aside>
        </div>

        <form className="assistant-composer" onSubmit={onSubmit}>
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
    </section>
  );
}
