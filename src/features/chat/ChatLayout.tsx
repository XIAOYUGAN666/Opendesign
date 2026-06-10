import { FormEvent, KeyboardEvent, UIEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { BaseMessage } from "@langchain/core/messages";
import { HumanMessage } from "@langchain/core/messages";
import { useStream } from "@langchain/react";

import {
  fetchModelCatalog,
  fetchThreadCapabilities,
  fetchKnowledgeStatus,
  saveThreadModelSelection,
  saveThreadCapabilities as persistThreadCapabilities,
  type KnowledgeStatus,
  type ThreadCapabilities,
} from "../admin/api";
import { ChatShell } from "./components/ChatShell";
import { Composer } from "./components/Composer";
import { ConversationPane } from "./components/ConversationPane";
import { ModelSelector } from "./components/model-selector/ModelSelector";
import { TaskBoard } from "./components/TaskBoard";
import { ThreadSidebar } from "./components/ThreadSidebar";
import { McpThreadDialog } from "./components/McpThreadDialog";
import type {
  ModelCatalogItem,
  ModelCatalogResponse,
  ModelSelection,
} from "./components/model-selector/modelSelectorTypes";
import { normalizeModelSelection } from "./components/model-selector/modelSelectorTypes";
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
import { isRecord } from "./lib/values";
import { fetchAttachmentCapabilities } from "./extensions/attachments/api";
import { useAttachmentDrafts } from "./extensions/attachments/useAttachmentDrafts";
import type { AttachmentModelCapability } from "./extensions/attachments/types";
import { fetchThreadMcpSettings } from "../connectors/api";
import type { ThreadMcpSettings } from "../connectors/types";
import type {
  AgentState,
  AgentStateMcpSnapshot,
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
const DEFAULT_MODEL_SELECTION: ModelSelection = { mode: "auto" };
const DEFAULT_ATTACHMENT_CAPABILITY: AttachmentModelCapability = {
  supports: { image: false, pdf: false, text: false },
  supportedModels: [],
};
const SCROLL_BOTTOM_THRESHOLD = 96;

function attachmentModelIdForSelection(
  capability: AttachmentModelCapability,
  selection: ModelSelection,
): string | undefined {
  if (selection.mode === "manual") {
    return selection.model_id;
  }
  return capability.defaultModel;
}

function attachmentCapabilityForSelection(
  capability: AttachmentModelCapability,
  selection: ModelSelection,
): AttachmentModelCapability {
  const selectedModelId = attachmentModelIdForSelection(capability, selection);
  const selectedModel = selectedModelId ? capability.modelsByName?.[selectedModelId] : undefined;
  const fallbackModel = capability.defaultModel ? capability.modelsByName?.[capability.defaultModel] : undefined;
  if (selection.mode === "manual" && selectedModelId && !selectedModel) {
    return {
      ...capability,
      supports: { image: false, pdf: false, text: false },
    };
  }
  const model = selectedModel ?? fallbackModel;

  if (!model) {
    return capability;
  }

  return {
    ...capability,
    supports: {
      image: model.image,
      pdf: model.pdf,
      text: model.text,
    },
  };
}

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

function catalogModels(catalog: ModelCatalogResponse | null): ModelCatalogItem[] {
  return catalog?.providers.flatMap((provider) => provider.models) ?? [];
}

function selectionIsAvailable(
  selection: ModelSelection,
  catalog: ModelCatalogResponse | null,
): boolean {
  if (selection.mode === "auto") {
    return true;
  }
  return catalogModels(catalog).some((model) => model.id === selection.model_id);
}

function modelSelectionsEqual(left: ModelSelection, right: ModelSelection): boolean {
  if (left.mode !== right.mode) {
    return false;
  }
  if (left.mode === "auto") {
    return true;
  }
  return right.mode === "manual" && left.model_id === right.model_id;
}

function canSendWithModels(catalog: ModelCatalogResponse | null, error: string): boolean {
  return !error && catalogModels(catalog).length > 0;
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

function stringArray(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) {
    return undefined;
  }
  const items = value.filter((item): item is string => typeof item === "string");
  return items.length > 0 ? items : undefined;
}

function normalizeInterruptPayload(value: unknown): InterruptView["value"] | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  return {
    kind: typeof value.kind === "string" ? value.kind : undefined,
    tool_name: typeof value.tool_name === "string" ? value.tool_name : undefined,
    risk_level: typeof value.risk_level === "string" ? value.risk_level : undefined,
    args: value.args,
    message: typeof value.message === "string" ? value.message : undefined,
    allowed_decisions: stringArray(value.allowed_decisions),
  };
}

function normalizeInterruptView(value: unknown): InterruptView | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  const id = typeof value.id === "string" ? value.id : undefined;
  const namespace = stringArray(value.namespace) ?? stringArray(value.ns);
  const interruptValue = normalizeInterruptPayload(value.value);
  if (!id && !interruptValue) {
    return undefined;
  }
  return {
    id,
    namespace,
    ns: namespace,
    value: interruptValue,
  };
}

function flattenInterrupts(value: unknown): InterruptView[] {
  const interrupt = normalizeInterruptView(value);
  if (interrupt) {
    return [interrupt];
  }
  if (Array.isArray(value)) {
    return value.map(normalizeInterruptView).filter((item): item is InterruptView => Boolean(item));
  }
  if (isRecord(value)) {
    return Object.values(value).flatMap(flattenInterrupts);
  }
  return [];
}

function uniqueInterrupts(interrupts: InterruptView[]): InterruptView[] {
  const seen = new Set<string>();
  return interrupts.filter((interrupt) => {
    const key = approvalInterruptKey(interrupt);
    if (!key || seen.has(key)) {
      return false;
    }
    seen.add(key);
    return true;
  });
}

function threadInterrupts(
  threads: ThreadSummary[],
  activeThreadId: string | null,
): InterruptView[] {
  const activeThread = threads.find((thread) => thread.thread_id === activeThreadId);
  if (!activeThread || activeThread.status !== "interrupted") {
    return [];
  }
  return flattenInterrupts(activeThread.interrupts);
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

function mcpSnapshotFromSettings(settings: ThreadMcpSettings | null): AgentStateMcpSnapshot {
  if (!settings) {
    return { enabled_connectors: [], enabled_tools: [], catalog_revision: "" };
  }
  const enabledConnectors = Object.entries(settings.connectors)
    .filter(([, value]) => value.enabled)
    .map(([connectorId]) => connectorId);
  const enabledTools = Object.values(settings.connectors).flatMap((value) =>
    value.enabled ? value.enabled_tools : [],
  );
  const snapshot: AgentStateMcpSnapshot = {
    enabled_connectors: enabledConnectors,
    enabled_tools: enabledTools,
    catalog_revision: settings.catalog_revision ?? "",
  };
  if (settings.skill_injections?.length) {
    snapshot.skill_injections = settings.skill_injections;
  }
  return snapshot;
}

export function ChatLayout() {
  const [threadId, setThreadId] = useState<string | null>(() => loadStoredThreadId());
  const [ignoredStreamThreadId, setIgnoredStreamThreadId] = useState<string | null>(null);
  const [capabilities, setCapabilities] = useState<ThreadCapabilities>(() =>
    loadCapabilities(loadStoredThreadId()),
  );
  const [threadMcpSettings, setThreadMcpSettings] = useState<ThreadMcpSettings | null>(null);
  const [isThreadMcpSettingsLoading, setIsThreadMcpSettingsLoading] = useState(false);
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [isThreadListLoading, setIsThreadListLoading] = useState(false);
  const [threadListError, setThreadListError] = useState("");
  const [draft, setDraft] = useState("");
  const [optimisticUserMessage, setOptimisticUserMessage] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [knowledgeStatus, setKnowledgeStatus] = useState<KnowledgeStatus | null>(null);
  const [isKnowledgeStatusLoading, setIsKnowledgeStatusLoading] = useState(false);
  const [knowledgeStatusMessage, setKnowledgeStatusMessage] = useState("");
  const [modelCatalog, setModelCatalog] = useState<ModelCatalogResponse | null>(null);
  const [isModelCatalogLoading, setIsModelCatalogLoading] = useState(true);
  const [modelCatalogError, setModelCatalogError] = useState("");
  const [modelSelection, setModelSelection] = useState<ModelSelection>(DEFAULT_MODEL_SELECTION);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [isRunCancelling, setIsRunCancelling] = useState(false);
  const [approvalDraftArgs, setApprovalDraftArgs] = useState("");
  const [approvalDraftError, setApprovalDraftError] = useState("");
  const [approvalSubmittingKey, setApprovalSubmittingKey] = useState<string | null>(null);
  const [consumedApprovalKeys, setConsumedApprovalKeys] = useState<Set<string>>(() => new Set());
  const [isAtThreadBottom, setIsAtThreadBottom] = useState(true);
  const [copyStatusMessage, setCopyStatusMessage] = useState("");
  const [isAttachmentSubmitting, setIsAttachmentSubmitting] = useState(false);
  const [attachmentCapabilityRegistry, setAttachmentCapabilityRegistry] =
    useState<AttachmentModelCapability>(DEFAULT_ATTACHMENT_CAPABILITY);
  const attachmentCapability = useMemo(
    () => attachmentCapabilityForSelection(attachmentCapabilityRegistry, modelSelection),
    [attachmentCapabilityRegistry, modelSelection],
  );
  const attachmentDrafts = useAttachmentDrafts(attachmentCapability);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const capabilitiesRef = useRef(capabilities);
  const threadMcpSettingsRef = useRef<ThreadMcpSettings | null>(threadMcpSettings);
  const threadMcpSettingsLoadingRef = useRef(false);
  const threadMcpSettingsRevisionRef = useRef(0);
  const modelSelectionRef = useRef<ModelSelection>(DEFAULT_MODEL_SELECTION);
  const modelSelectionRevisionRef = useRef(0);
  const capabilityRevisionRef = useRef(0);
  const knowledgeStatusRef = useRef<KnowledgeStatus | null>(knowledgeStatus);
  const approvalSubmittingKeyRef = useRef<string | null>(null);
  const isSubmittingRef = useRef(false);
  const consumedApprovalKeysRef = useRef<Set<string>>(new Set());
  const activeRunIdRef = useRef<string | null>(null);

  function setThreadMcpLoading(nextLoading: boolean): void {
    threadMcpSettingsLoadingRef.current = nextLoading;
    setIsThreadMcpSettingsLoading(nextLoading);
  }

  function resetThreadMcpSettings(nextLoading: boolean): void {
    threadMcpSettingsRef.current = null;
    setThreadMcpSettings(null);
    setThreadMcpLoading(nextLoading);
  }

  const stream = useStream<AgentState>({
    apiUrl: AGENT_SERVER_URL,
    assistantId: ASSISTANT_ID,
    transport: "sse",
    threadId,
    initialValues: {
      messages: [],
      ...DEFAULT_CAPABILITIES,
      mcp: mcpSnapshotFromSettings(null),
      model_selection: DEFAULT_MODEL_SELECTION,
    },
    onThreadId: (nextThreadId) => {
      setIgnoredStreamThreadId(null);
      window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
      resetThreadMcpSettings(true);
      setThreadId(nextThreadId);
      saveCapabilities(nextThreadId, capabilitiesRef.current);
      void persistThreadCapabilities(nextThreadId, capabilitiesRef.current).catch((error) => {
        const message = error instanceof Error ? error.message : "保存会话能力失败";
        setSubmitError(message);
      });
      void saveThreadModelSelection(nextThreadId, modelSelectionRef.current).catch((error) => {
        const message = error instanceof Error ? error.message : "保存模型选择失败";
        setSubmitError(message);
      });
    },
    onCreated: (run) => {
      activeRunIdRef.current = run.run_id;
      setActiveRunId(run.run_id);
    },
  });

  const messages = stream.messages as BaseMessage[];
  const toolCalls = stream.toolCalls;
  const streamValues = (
    (stream as unknown as { values?: AgentState }).values ?? { messages: [] }
  ) as AgentState;
  const rawActiveThreadId = stream.threadId ?? threadId;
  const activeThreadId =
    rawActiveThreadId && rawActiveThreadId === ignoredStreamThreadId
      ? threadId
      : rawActiveThreadId;
  const interruptCandidates = uniqueInterrupts([
    ...flattenInterrupts((stream as unknown as { interrupt?: unknown }).interrupt),
    ...flattenInterrupts((stream as unknown as { interrupts?: unknown }).interrupts),
    ...flattenInterrupts(
      isRecord(streamValues)
        ? (streamValues as Record<string, unknown>).__interrupt__
        : undefined,
    ),
    ...threadInterrupts(threads, activeThreadId),
  ]);
  const rawActiveInterrupt = interruptCandidates[0];
  const rawActiveInterruptKey = approvalInterruptKey(rawActiveInterrupt);
  const activeInterrupt =
    rawActiveInterruptKey && consumedApprovalKeys.has(rawActiveInterruptKey)
      ? undefined
      : rawActiveInterrupt;
  const activeInterruptKey = approvalInterruptKey(activeInterrupt);
  const isApprovalSubmitting = Boolean(
    activeInterruptKey && approvalSubmittingKey === activeInterruptKey,
  );
  const agentTodos = normalizeAgentTodos(streamValues.agent_todos);
  const agentTasks = normalizeAgentTasks(streamValues.agent_tasks);
  const backgroundTasks = normalizeBackgroundTasks(streamValues.background_tasks);
  const teamMembers = normalizeTeamMembers(streamValues.team_members);
  const teamMessages = normalizeTeamMessages(streamValues.team_messages);
  const teamProtocols = normalizeTeamProtocols(streamValues.team_protocols);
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
      return "正在思考...";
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
    isAttachmentSubmitting ||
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
    threadMcpSettingsRef.current = threadMcpSettings;
  }, [threadMcpSettings]);

  useEffect(() => {
    activeThreadIdRef.current = activeThreadId;
  }, [activeThreadId]);

  useEffect(() => {
    let cancelled = false;
    void fetchAttachmentCapabilities(AGENT_SERVER_URL)
      .then((capability) => {
        if (!cancelled) {
          setAttachmentCapabilityRegistry(capability);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAttachmentCapabilityRegistry({
            supports: { image: false, pdf: false, text: false },
            supportedModels: [],
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setIsModelCatalogLoading(true);
    setModelCatalogError("");
    void fetchModelCatalog()
      .then((catalog) => {
        if (cancelled) {
          return;
        }
        setModelCatalog(catalog);
        if (!selectionIsAvailable(modelSelectionRef.current, catalog)) {
          modelSelectionRef.current = DEFAULT_MODEL_SELECTION;
          setModelSelection(DEFAULT_MODEL_SELECTION);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setModelCatalogError(error instanceof Error ? error.message : "模型加载失败");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsModelCatalogLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const next = normalizeModelSelection(streamValues.model_selection);
    if (!selectionIsAvailable(next, modelCatalog)) {
      modelSelectionRef.current = DEFAULT_MODEL_SELECTION;
      setModelSelection(DEFAULT_MODEL_SELECTION);
      return;
    }
    modelSelectionRef.current = next;
    setModelSelection(next);
  }, [modelCatalog, streamValues.model_selection]);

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

  async function updateModelSelection(nextSelection: ModelSelection): Promise<void> {
    const next = normalizeModelSelection(nextSelection);
    if (!selectionIsAvailable(next, modelCatalog)) {
      return;
    }

    setSubmitError("");
    modelSelectionRevisionRef.current += 1;
    const requestRevision = modelSelectionRevisionRef.current;
    modelSelectionRef.current = next;
    setModelSelection(next);

    const currentThreadId = activeThreadIdRef.current;
    if (!currentThreadId) {
      return;
    }

    try {
      const persisted = await saveThreadModelSelection(currentThreadId, next);
      if (
        activeThreadIdRef.current !== currentThreadId ||
        modelSelectionRevisionRef.current !== requestRevision ||
        !modelSelectionsEqual(modelSelectionRef.current, next)
      ) {
        return;
      }
      const normalizedPersisted = normalizeModelSelection(persisted);
      modelSelectionRef.current = normalizedPersisted;
      setModelSelection(normalizedPersisted);
    } catch (error) {
      if (
        activeThreadIdRef.current !== currentThreadId ||
        modelSelectionRevisionRef.current !== requestRevision ||
        !modelSelectionsEqual(modelSelectionRef.current, next)
      ) {
        return;
      }
      const message = error instanceof Error ? error.message : "保存模型选择失败";
      setSubmitError(message);
      modelSelectionRef.current = DEFAULT_MODEL_SELECTION;
      setModelSelection(DEFAULT_MODEL_SELECTION);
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
    activeRunIdRef.current = null;
    setActiveRunId(null);
    setIsRunCancelling(false);
  }, [stream.isLoading]);

  useEffect(() => {
    setApprovalDraftArgs(formatToolValue(activeInterrupt?.value?.args));
    setApprovalDraftError("");
  }, [activeInterruptKey]);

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

  useEffect(() => {
    threadMcpSettingsRevisionRef.current += 1;
    const requestRevision = threadMcpSettingsRevisionRef.current;
    if (!activeThreadId) {
      resetThreadMcpSettings(false);
      return;
    }

    resetThreadMcpSettings(true);
    let cancelled = false;
    void fetchThreadMcpSettings(activeThreadId)
      .then((settings) => {
        if (!cancelled && threadMcpSettingsRevisionRef.current === requestRevision) {
          threadMcpSettingsRef.current = settings;
          setThreadMcpSettings(settings);
          setThreadMcpLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled && threadMcpSettingsRevisionRef.current === requestRevision) {
          resetThreadMcpSettings(false);
        }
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

  async function ensureThreadForSubmit(): Promise<string> {
    const currentThreadId = activeThreadIdRef.current ?? stream.threadId ?? threadId;
    if (currentThreadId) {
      return currentThreadId;
    }

    const threadsClient = stream.client.threads as typeof stream.client.threads & {
      create: (payload?: { metadata?: Record<string, unknown> }) => Promise<{
        thread_id?: string;
        threadId?: string;
      }>;
    };
    const createdThread = await threadsClient.create({
      metadata: { user_id: LANGGRAPH_USER_ID },
    });
    const createdThreadShape = createdThread as { thread_id?: string; threadId?: string };
    const nextThreadId = createdThreadShape.thread_id ?? createdThreadShape.threadId;
    if (!nextThreadId) {
      throw new Error("创建会话失败");
    }

    setIgnoredStreamThreadId(null);
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
    activeThreadIdRef.current = nextThreadId;
    setThreadId(nextThreadId);
    saveCapabilities(nextThreadId, capabilitiesRef.current);
    void persistThreadCapabilities(nextThreadId, capabilitiesRef.current).catch((error) => {
      const message = error instanceof Error ? error.message : "保存会话能力失败";
      setSubmitError(message);
    });
    void saveThreadModelSelection(nextThreadId, modelSelectionRef.current).catch((error) => {
      const message = error instanceof Error ? error.message : "保存模型选择失败";
      setSubmitError(message);
    });
    return nextThreadId;
  }

  async function submitMessage(): Promise<void> {
    if (isSubmittingRef.current) {
      return;
    }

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
    if (!canSendWithModels(modelCatalog, modelCatalogError)) {
      setSubmitError(modelCatalogError ? "模型加载失败" : "未配置模型");
      return;
    }
    if (threadMcpSettingsLoadingRef.current) {
      setSubmitError("连接器设置加载中，请稍后再发送。");
      return;
    }

    isSubmittingRef.current = true;
    setIsAttachmentSubmitting(true);
    try {
      let pendingAttachments: unknown[] = [];
      if (attachmentDrafts.drafts.length > 0) {
        const attachmentModelId = attachmentModelIdForSelection(
          attachmentCapabilityRegistry,
          modelSelectionRef.current,
        );
        if (!attachmentModelId) {
          throw new Error("附件模型能力未加载");
        }
        const currentThreadId = await ensureThreadForSubmit();
        pendingAttachments = await attachmentDrafts.uploadReadyDrafts(
          AGENT_SERVER_URL,
          currentThreadId,
          attachmentModelId,
        );
      }

      setDraft("");
      setOptimisticUserMessage(content);
      setSubmitError("");
      if (!stream.isLoading) {
        activeRunIdRef.current = null;
        setActiveRunId(null);
      }
      await (stream.submit as (values: unknown, options?: unknown) => Promise<void>)(
        {
          messages: [{ type: "human", content }],
          pending_attachments: pendingAttachments,
          ...capabilitiesRef.current,
          mcp: mcpSnapshotFromSettings(threadMcpSettingsRef.current),
          model_selection: modelSelectionRef.current,
        },
        {
          multitaskStrategy: "enqueue",
          context: { user_id: LANGGRAPH_USER_ID },
        },
      );
      attachmentDrafts.clearDrafts();
    } catch (error) {
      setOptimisticUserMessage("");
      const message = error instanceof Error ? error.message : "附件上传失败";
      setSubmitError(message || "附件上传失败");
    } finally {
      isSubmittingRef.current = false;
      setIsAttachmentSubmitting(false);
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
    if (stream.isLoading) {
      void stopRun();
    }
    if (stream.threadId ?? activeThreadIdRef.current) {
      setIgnoredStreamThreadId(stream.threadId ?? activeThreadIdRef.current);
    }
    window.localStorage.removeItem(THREAD_STORAGE_KEY);
    const nextCapabilities = loadCapabilities(null);
    capabilitiesRef.current = nextCapabilities;
    modelSelectionRevisionRef.current += 1;
    modelSelectionRef.current = DEFAULT_MODEL_SELECTION;
    resetThreadMcpSettings(false);
    setThreadId(null);
    setCapabilities(nextCapabilities);
    setModelSelection(DEFAULT_MODEL_SELECTION);
    setDraft("");
    attachmentDrafts.clearDrafts();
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
      await fetch(`${AGENT_SERVER_URL.replace(/\/+$/, "")}/api/threads/${encodeURIComponent(nextThreadId)}/attachments`, {
        method: "DELETE",
      }).catch(() => undefined);

      const remainingThreads = threads.filter((thread) => thread.thread_id !== nextThreadId);
      setThreads(remainingThreads);

      if (activeThreadIdRef.current !== nextThreadId) {
        return;
      }

      setIgnoredStreamThreadId(nextThreadId);
      window.localStorage.removeItem(THREAD_STORAGE_KEY);
      const nextCapabilities = loadCapabilities(null);
      capabilitiesRef.current = nextCapabilities;
      modelSelectionRevisionRef.current += 1;
      modelSelectionRef.current = DEFAULT_MODEL_SELECTION;
      resetThreadMcpSettings(false);
      setThreadId(null);
      setCapabilities(nextCapabilities);
      setModelSelection(DEFAULT_MODEL_SELECTION);
      setDraft("");
      attachmentDrafts.clearDrafts();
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
      const runIdToCancel = activeRunIdRef.current ?? activeRunId;
      const threadIdToCancel = activeThreadIdRef.current ?? stream.threadId ?? threadId;
      let cancelError: unknown = null;

      if (threadIdToCancel && runIdToCancel) {
        try {
          const runsClient = stream.client.runs as typeof stream.client.runs & {
            cancel: (
              threadId: string,
              runId: string,
              wait?: boolean,
              action?: "interrupt" | "rollback",
            ) => Promise<unknown>;
          };
          await runsClient.cancel(threadIdToCancel, runIdToCancel, false, "interrupt");
        } catch (error) {
          cancelError = error;
        }
      }

      await stream.stop();
      activeRunIdRef.current = null;
      setActiveRunId(null);
      if (cancelError) {
        throw cancelError;
      }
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
      void stopRun();
    }
    setIgnoredStreamThreadId(null);
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
    const nextCapabilities = loadCapabilities(nextThreadId);
    capabilitiesRef.current = nextCapabilities;
    modelSelectionRevisionRef.current += 1;
    modelSelectionRef.current = DEFAULT_MODEL_SELECTION;
    resetThreadMcpSettings(true);
    setThreadId(nextThreadId);
    setCapabilities(nextCapabilities);
    setModelSelection(DEFAULT_MODEL_SELECTION);
    setDraft("");
    attachmentDrafts.clearDrafts();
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

  const canSendModelRequest = canSendWithModels(modelCatalog, modelCatalogError);
  const modelDisabledReason = isModelCatalogLoading
    ? "模型加载中"
    : modelCatalogError
      ? "模型加载失败"
      : "未配置模型";
  const sendDisabledReason = isAttachmentSubmitting
    ? "正在上传附件"
    : isThreadMcpSettingsLoading
      ? "连接器设置加载中"
      : modelDisabledReason;
  const modelSelectorStatusLabel = modelCatalogError
    ? "模型加载失败"
    : !canSendModelRequest && !isModelCatalogLoading
      ? "未配置模型"
      : undefined;

  function onMcpSettingsSaved(settings: ThreadMcpSettings): void {
    if (settings.thread_id !== activeThreadIdRef.current) {
      return;
    }
    threadMcpSettingsRevisionRef.current += 1;
    threadMcpSettingsRef.current = settings;
    setThreadMcpLoading(false);
    setThreadMcpSettings(settings);
  }

  return (
    <ChatShell
      activeThreadId={activeThreadId}
      isLoading={stream.isLoading}
      modelSelector={
        <>
          <ModelSelector
            catalog={modelCatalog}
            disabled={stream.isLoading}
            isLoading={isModelCatalogLoading}
            onSelect={(next) => void updateModelSelection(next)}
            selection={modelSelection}
            selectedModel={streamValues.selected_model}
            statusLabel={modelSelectorStatusLabel}
          />
          <McpThreadDialog threadId={activeThreadId} onSaved={onMcpSettingsSaved} />
        </>
      }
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
          isSendDisabled={
            !canSendModelRequest || isAttachmentSubmitting || isThreadMcpSettingsLoading
          }
          isSubmitting={isAttachmentSubmitting}
          isStopping={isRunCancelling}
          knowledgeStatusMessage={knowledgeStatusMessage}
          attachmentDrafts={attachmentDrafts.drafts}
          attachmentError={attachmentDrafts.validationError}
          onAddAttachmentFiles={attachmentDrafts.addFiles}
          onDraftChange={setDraft}
          onKeyDown={onKeyDown}
          onRemoveAttachment={attachmentDrafts.removeDraft}
          onSubmit={onSubmit}
          onToggleCapability={updateCapability}
          sendDisabledReason={sendDisabledReason}
        />
      }
      taskBoard={<TaskBoard tasks={agentTasks} />}
    />
  );
}
