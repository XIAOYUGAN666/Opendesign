import { FormEvent, KeyboardEvent, UIEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { BaseMessage } from "@langchain/core/messages";
import { HumanMessage } from "@langchain/core/messages";
import { useStream } from "@langchain/react";

import {
  fetchThreadCapabilities,
  fetchKnowledgeStatus,
  saveThreadCapabilities as persistThreadCapabilities,
  type KnowledgeStatus,
  type ThreadCapabilities,
} from "../admin/api";
import { ChatShell } from "./components/ChatShell";
import { Composer } from "./components/Composer";
import { ConversationPane } from "./components/ConversationPane";
import { TaskBoard } from "./components/TaskBoard";
import { ThreadSidebar } from "./components/ThreadSidebar";
import {
  normalizeAgentTasks,
  normalizeAgentTodos,
  normalizeBackgroundTasks,
  normalizeTeamMembers,
  normalizeTeamMessages,
  normalizeTeamProtocols,
} from "./lib/agentState";
import {
  isHumanMessage,
  isUnknownHumanMessage,
  messageText,
  messageTextFromUnknown,
} from "./lib/messages";
import {
  formatToolValue,
} from "./lib/toolCalls";
import { buildToolCallGroups } from "./lib/toolCallViews";
import type {
  AgentState,
  InterruptView,
  ThreadSummary,
} from "./types";
import "./chat.css";

const THREAD_STORAGE_KEY = "opendesign.langgraph.thread_id";
const CAPABILITY_STORAGE_PREFIX = "opendesign.thread.capabilities.";
const ASSISTANT_ID = import.meta.env.VITE_LANGGRAPH_ASSISTANT_ID || "agent";
const AGENT_SERVER_URL = import.meta.env.VITE_LANGGRAPH_API_URL || "http://127.0.0.1:2024";
const LANGGRAPH_USER_ID = import.meta.env.VITE_LANGGRAPH_USER_ID || "local-user";
const DEFAULT_CAPABILITIES: ThreadCapabilities = {
  web_search_enabled: false,
  dlubal_knowledge_enabled: false,
};
const SCROLL_BOTTOM_THRESHOLD = 96;

function isScrolledNearBottom(element: HTMLElement): boolean {
  const distanceFromBottom = element.scrollHeight - element.scrollTop - element.clientHeight;
  return distanceFromBottom <= SCROLL_BOTTOM_THRESHOLD;
}

function conversationMarkdown(messages: BaseMessage[]): string {
  return messages
    .map((message) => {
      if (isHumanMessage(message)) {
        return `## 你\n\n${messageText(message).trim()}`;
      }
      return `## OpenDesign\n\n${messageText(message).trim()}`;
    })
    .filter((entry) => entry.trim().length > 0)
    .join("\n\n");
}

function loadStoredThreadId(): string | null {
  const value = window.localStorage.getItem(THREAD_STORAGE_KEY);
  return value && value.trim() ? value : null;
}

function isNotFoundError(error: unknown): boolean {
  const text = error instanceof Error ? error.message : String(error ?? "");
  return text.includes("404") || text.toLowerCase().includes("not found");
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

function threadTitle(thread: ThreadSummary): string {
  const messages = Array.isArray(thread.values?.messages) ? thread.values.messages : [];
  const latestHuman = [...messages].reverse().find(isUnknownHumanMessage);
  const text = messageTextFromUnknown(latestHuman).trim();
  if (!text) {
    return shortThreadId(thread.thread_id);
  }
  return text.length > 34 ? `${text.slice(0, 34)}...` : text;
}

function approvalInterruptKey(interrupt: InterruptView | undefined): string | null {
  if (!interrupt) {
    return null;
  }
  if (interrupt.id) {
    return interrupt.id;
  }
  const namespace = Array.isArray(interrupt.namespace) ? interrupt.namespace.join("/") : "";
  const kind = interrupt.value?.kind ?? "";
  const toolName = interrupt.value?.tool_name ?? "";
  return `${namespace}:${kind}:${toolName}:${formatToolValue(interrupt.value?.args)}`;
}

function toolCallGroupCount(groups: ReturnType<typeof buildToolCallGroups>): number {
  let count = groups.unassigned.length;
  groups.byMessageKey.forEach((toolCallsForMessage) => {
    count += toolCallsForMessage.length;
  });
  return count;
}

function isAlreadyConsumedInterruptError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error ?? "");
  return message.includes("Unknown or already-consumed interrupt");
}

export function ChatLayout() {
  const [threadId, setThreadId] = useState<string | null>(() => loadStoredThreadId());
  const [ignoredStreamThreadId, setIgnoredStreamThreadId] = useState<string | null>(null);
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
  const [approvalSubmittingKey, setApprovalSubmittingKey] = useState<string | null>(null);
  const [consumedApprovalKeys, setConsumedApprovalKeys] = useState<Set<string>>(() => new Set());
  const [isAtThreadBottom, setIsAtThreadBottom] = useState(true);
  const [copyStatusMessage, setCopyStatusMessage] = useState("");
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const capabilitiesRef = useRef(capabilities);
  const capabilityRevisionRef = useRef(0);
  const knowledgeStatusRef = useRef<KnowledgeStatus | null>(knowledgeStatus);
  const approvalSubmittingKeyRef = useRef<string | null>(null);
  const consumedApprovalKeysRef = useRef<Set<string>>(new Set());

  const stream = useStream<AgentState>({
    apiUrl: AGENT_SERVER_URL,
    assistantId: ASSISTANT_ID,
    transport: "sse",
    threadId,
    initialValues: { messages: [], ...DEFAULT_CAPABILITIES },
    onThreadId: (nextThreadId) => {
      setIgnoredStreamThreadId(null);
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
  const rawActiveInterrupt = ((stream as unknown as { interrupt?: InterruptView }).interrupt ?? interrupts[0]);
  const rawActiveInterruptKey = approvalInterruptKey(rawActiveInterrupt);
  const activeInterrupt =
    rawActiveInterruptKey && consumedApprovalKeys.has(rawActiveInterruptKey)
      ? undefined
      : rawActiveInterrupt;
  const activeInterruptKey = approvalInterruptKey(activeInterrupt);
  const isApprovalSubmitting = Boolean(
    activeInterruptKey && approvalSubmittingKey === activeInterruptKey,
  );
  const streamValues = (
    (stream as unknown as { values?: AgentState }).values ?? { messages: [] }
  ) as AgentState;
  const agentTodos = normalizeAgentTodos(streamValues.agent_todos);
  const agentTasks = normalizeAgentTasks(streamValues.agent_tasks);
  const backgroundTasks = normalizeBackgroundTasks(streamValues.background_tasks);
  const teamMembers = normalizeTeamMembers(streamValues.team_members);
  const teamMessages = normalizeTeamMessages(streamValues.team_messages);
  const teamProtocols = normalizeTeamProtocols(streamValues.team_protocols);
  const rawActiveThreadId = stream.threadId ?? threadId;
  const activeThreadId =
    rawActiveThreadId && rawActiveThreadId === ignoredStreamThreadId
      ? threadId
      : rawActiveThreadId;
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

  const toolCallGroups = useMemo(
    () => buildToolCallGroups(messages, toolCalls),
    [messages, toolCalls],
  );
  const totalToolCallCount = useMemo(() => toolCallGroupCount(toolCallGroups), [toolCallGroups]);

  const hasRunActivity =
    stream.isLoading ||
    isRunCancelling ||
    Boolean(activeRunId) ||
    Boolean(stream.error) ||
    Boolean(submitError) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    Boolean(activeInterrupt);

  const scrollToThreadBottom = useCallback((behavior: ScrollBehavior = "smooth") => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    element.scrollTo({ top: element.scrollHeight, behavior });
    setIsAtThreadBottom(true);
  }, []);

  const onThreadScroll = useCallback((event: UIEvent<HTMLDivElement>) => {
    setIsAtThreadBottom(isScrolledNearBottom(event.currentTarget));
  }, []);

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    if (!isScrolledNearBottom(element)) {
      setIsAtThreadBottom(false);
      return;
    }
    scrollToThreadBottom("smooth");
  }, [visibleMessages, stream.isLoading, hasRunActivity, scrollToThreadBottom]);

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
  }, [activeInterrupt, activeInterruptKey]);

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
    if (!content) {
      if (stream.isLoading) {
        await stopRun();
      }
      return;
    }
    if (isRunCancelling) {
      return;
    }

    setDraft("");
    setOptimisticUserMessage(content);
    setSubmitError("");
    if (!stream.isLoading) {
      setActiveRunId(null);
    }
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
    if (stream.threadId ?? activeThreadIdRef.current) {
      setIgnoredStreamThreadId(stream.threadId ?? activeThreadIdRef.current);
    }
    window.localStorage.removeItem(THREAD_STORAGE_KEY);
    const nextCapabilities = loadCapabilities(null);
    capabilitiesRef.current = nextCapabilities;
    setThreadId(null);
    setCapabilities(nextCapabilities);
    setDraft("");
    setOptimisticUserMessage("");
    setSubmitError("");
  }

  async function deleteThread(nextThreadId: string): Promise<void> {
    setThreadListError("");
    try {
      const threadsClient = stream.client.threads as typeof stream.client.threads & {
        delete: (threadIdToDelete: string) => Promise<unknown>;
      };
      await threadsClient.delete(nextThreadId);

      const remainingThreads = threads.filter((thread) => thread.thread_id !== nextThreadId);
      setThreads(remainingThreads);

      if (activeThreadIdRef.current !== nextThreadId) {
        return;
      }

      setIgnoredStreamThreadId(nextThreadId);
      window.localStorage.removeItem(THREAD_STORAGE_KEY);
      const nextCapabilities = loadCapabilities(null);
      capabilitiesRef.current = nextCapabilities;
      setThreadId(null);
      setCapabilities(nextCapabilities);
      setDraft("");
      setOptimisticUserMessage("");
      setSubmitError("");
    } catch (error) {
      const message = error instanceof Error ? error.message : "删除会话失败";
      setThreadListError(message);
    }
  }

  async function exportConversation(): Promise<void> {
    const markdown = conversationMarkdown(visibleMessages);
    if (!markdown.trim()) {
      setCopyStatusMessage("当前会话还没有可复制的消息。");
      return;
    }
    try {
      await navigator.clipboard?.writeText(markdown);
      setCopyStatusMessage("会话已复制为 Markdown。");
    } catch {
      setCopyStatusMessage("无法复制会话 Markdown。");
    }
  }

  async function stopRun(): Promise<void> {
    if (!stream.isLoading || isRunCancelling) {
      return;
    }

    setSubmitError("");
    setIsRunCancelling(true);
    try {
      await stream.stop();
      setActiveRunId(null);
    } catch (error) {
      const message = error instanceof Error ? error.message : "取消运行失败";
      setSubmitError(message);
    } finally {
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
    setIgnoredStreamThreadId(null);
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
    const nextCapabilities = loadCapabilities(nextThreadId);
    capabilitiesRef.current = nextCapabilities;
    setThreadId(nextThreadId);
    setCapabilities(nextCapabilities);
    setDraft("");
    setOptimisticUserMessage("");
    setSubmitError("");
    approvalSubmittingKeyRef.current = null;
    consumedApprovalKeysRef.current = new Set();
    setApprovalSubmittingKey(null);
    setConsumedApprovalKeys(new Set());
  }

  function approvalAllows(decision: "approve" | "edit" | "reject"): boolean {
    const allowed = activeInterrupt?.value?.allowed_decisions;
    return !Array.isArray(allowed) || allowed.includes(decision);
  }

  async function respondToApproval(type: "approve" | "edit" | "reject"): Promise<void> {
    if (!activeInterrupt) {
      return;
    }
    const approvalKey = approvalInterruptKey(activeInterrupt);
    if (
      approvalKey &&
      (approvalSubmittingKeyRef.current === approvalKey ||
        consumedApprovalKeysRef.current.has(approvalKey))
    ) {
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
    setSubmitError("");
    if (approvalKey) {
      approvalSubmittingKeyRef.current = approvalKey;
      setApprovalSubmittingKey(approvalKey);
    }
    try {
      await (stream.respond as (response: unknown, target?: unknown) => Promise<void>)(
        response,
        target,
      );
      if (approvalKey) {
        consumedApprovalKeysRef.current = new Set([
          ...consumedApprovalKeysRef.current,
          approvalKey,
        ]);
        setConsumedApprovalKeys(new Set(consumedApprovalKeysRef.current));
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "提交确认失败";
      if (approvalKey && isAlreadyConsumedInterruptError(error)) {
        consumedApprovalKeysRef.current = new Set([
          ...consumedApprovalKeysRef.current,
          approvalKey,
        ]);
        setConsumedApprovalKeys(new Set(consumedApprovalKeysRef.current));
        setSubmitError("");
        return;
      }
      setSubmitError(message);
    } finally {
      if (approvalKey && approvalSubmittingKeyRef.current === approvalKey) {
        approvalSubmittingKeyRef.current = null;
        setApprovalSubmittingKey(null);
      }
    }
  }

  return (
    <ChatShell
      activeThreadId={activeThreadId}
      isLoading={stream.isLoading}
      onExportConversation={() => void exportConversation()}
      shortThreadId={shortThreadId}
      sidebar={
        <ThreadSidebar
          activeThreadId={activeThreadId}
          isLoading={stream.isLoading}
          isThreadListLoading={isThreadListLoading}
          onDeleteThread={(threadIdToDelete) => void deleteThread(threadIdToDelete)}
          onNewThread={startNewThread}
          onRefreshThreads={refreshThreads}
          onSwitchThread={switchThread}
          shortThreadId={shortThreadId}
          threadListError={threadListError}
          threadTitle={threadTitle}
          threads={threads}
        />
      }
      conversation={
        <ConversationPane
          activeInterrupt={activeInterrupt}
          activeRunId={activeRunId}
          agentTodos={agentTodos}
          backgroundTasks={backgroundTasks}
          teamMembers={teamMembers}
          teamMessages={teamMessages}
          teamProtocols={teamProtocols}
          approvalAllows={approvalAllows}
          approvalDraftArgs={approvalDraftArgs}
          approvalDraftError={approvalDraftError}
          isApprovalSubmitting={isApprovalSubmitting}
          hasRunActivity={hasRunActivity}
          isAtThreadBottom={isAtThreadBottom}
          isLoading={stream.isLoading}
          isRunCancelling={isRunCancelling}
          latestRunLabel={latestRunLabel}
          onApprovalDraftChange={setApprovalDraftArgs}
          onRespondToApproval={(type) => void respondToApproval(type)}
          onScrollToBottom={() => scrollToThreadBottom("smooth")}
          onSelectPrompt={setDraft}
          onThreadScroll={onThreadScroll}
          onStopRun={() => void stopRun()}
          scrollRef={scrollRef}
          streamError={stream.error}
          submitError={submitError}
          copyStatusMessage={copyStatusMessage}
          totalToolCallCount={totalToolCallCount}
          toolCallGroups={toolCallGroups}
          visibleMessages={visibleMessages}
        />
      }
      composer={
        <Composer
          capabilities={capabilities}
          dlubalStatus={dlubalStatusLabel(
            knowledgeStatus,
            capabilities.dlubal_knowledge_enabled,
            isKnowledgeStatusLoading,
          )}
          draft={draft}
          isLoading={stream.isLoading}
          isStopping={isRunCancelling}
          knowledgeStatusMessage={knowledgeStatusMessage}
          onDraftChange={setDraft}
          onKeyDown={onKeyDown}
          onSubmit={onSubmit}
          onToggleCapability={updateCapability}
        />
      }
      taskBoard={<TaskBoard tasks={agentTasks} />}
    />
  );
}
