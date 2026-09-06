"use client";

import {
  AssistantRuntimeProvider,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";

import { Thread } from "@/components/assistant-ui/elements/thread.aui";
import {
  useAgentServerLifecycle,
  type UseAgentServerLifecycleResult,
} from "@/hooks/use-agent-server-lifecycle";
import {
  createRemoteThreadListAdapter,
  hasThreadTitle,
  type ThreadListRequestStatus,
} from "@/lib/agent-server/thread-list-adapter";

type AgentServerRuntimeContextValue = UseAgentServerLifecycleResult;

export type AgentServerThreadListStatus = {
  readonly status: ThreadListRequestStatus;
  readonly isLoading: boolean;
  readonly isLoadingMore: boolean;
  readonly hasMore: boolean;
  readonly reload: () => Promise<void>;
};

export type AgentModelId =
  | "deepseek:deepseek-v4-flash"
  | "deepseek:deepseek-v4-pro"
  | "openai:gpt-5.6-luna"
  | "openai:gpt-5.4-nano";

export type AgentReasoningEffort = "low" | "medium" | "high" | "xhigh" | "max";

export type AgentModelSelection = {
  readonly model: AgentModelId;
  readonly reasoningEffort: AgentReasoningEffort;
};

export type AgentModelSelectionState = {
  readonly selection: AgentModelSelection;
  readonly setSelection: (selection: AgentModelSelection) => void;
};

const MODEL_SELECTION_STORAGE_KEY = "agent-model-selection.v1";
const DEFAULT_AGENT_MODEL_SELECTION: AgentModelSelection = {
  model: "deepseek:deepseek-v4-flash",
  reasoningEffort: "high",
};
const MODEL_REASONING_EFFORTS: Readonly<
  Record<AgentModelId, readonly AgentReasoningEffort[]>
> = {
  "deepseek:deepseek-v4-flash": ["low", "high", "max"],
  "deepseek:deepseek-v4-pro": ["high", "max"],
  "openai:gpt-5.6-luna": ["low", "medium", "high", "xhigh"],
  "openai:gpt-5.4-nano": ["low", "medium", "high", "xhigh"],
};

const AgentServerRuntimeContext = createContext<
  AgentServerRuntimeContextValue | undefined
>(undefined);

const AgentServerThreadListContext = createContext<
  AgentServerThreadListStatus | undefined
>(undefined);
const AgentModelSelectionContext = createContext<
  AgentModelSelectionState | undefined
>(undefined);

export function MyAssistantProvider({ children }: PropsWithChildren) {
  const lifecycle = useAgentServerLifecycle();

  return (
    <AgentServerRuntimeContext.Provider value={lifecycle}>
      {lifecycle.state.phase === "ready" ? (
        <ReadyAssistantRuntime connection={lifecycle.state.connection}>
          {children}
        </ReadyAssistantRuntime>
      ) : (
        children
      )}
    </AgentServerRuntimeContext.Provider>
  );
}

function isAgentModelSelection(value: unknown): value is AgentModelSelection {
  if (!value || typeof value !== "object") return false;

  const candidate = value as Record<string, unknown>;
  if (
    typeof candidate.model !== "string" ||
    typeof candidate.reasoningEffort !== "string"
  ) {
    return false;
  }

  return (
    candidate.model in MODEL_REASONING_EFFORTS &&
    MODEL_REASONING_EFFORTS[candidate.model as AgentModelId].includes(
      candidate.reasoningEffort as AgentReasoningEffort,
    )
  );
}

function readPersistedModelSelections(): Record<string, AgentModelSelection> {
  if (typeof window === "undefined") return {};

  try {
    const serialized = window.localStorage.getItem(MODEL_SELECTION_STORAGE_KEY);
    if (!serialized) return {};
    const parsed: unknown = JSON.parse(serialized);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return {};
    }

    return Object.fromEntries(
      Object.entries(parsed).filter(
        ([threadId, selection]) =>
          threadId.length > 0 && isAgentModelSelection(selection),
      ),
    ) as Record<string, AgentModelSelection>;
  } catch {
    return {};
  }
}

function AgentModelSelectionProvider({ children }: PropsWithChildren) {
  const aui = useAui();
  const activeThread = useAuiState((state) =>
    state.threads.threadItems.find(
      (thread) => thread.id === state.threads.mainThreadId,
    ),
  );
  const [localSelections, setLocalSelections] = useState<
    Record<string, AgentModelSelection>
  >({});
  const [persistedSelections, setPersistedSelections] = useState<
    Record<string, AgentModelSelection>
  >(readPersistedModelSelections);

  const threadId = activeThread?.id;
  const remoteId = activeThread?.remoteId;
  const selection =
    (threadId ? localSelections[threadId] : undefined) ??
    (remoteId ? persistedSelections[remoteId] : undefined) ??
    DEFAULT_AGENT_MODEL_SELECTION;

  const setSelection = useCallback(
    (nextSelection: AgentModelSelection) => {
      if (!threadId || !isAgentModelSelection(nextSelection)) return;

      setLocalSelections((current) => ({
        ...current,
        [threadId]: nextSelection,
      }));
      if (remoteId) {
        setPersistedSelections((current) => ({
          ...current,
          [remoteId]: nextSelection,
        }));
      }
    },
    [remoteId, threadId],
  );

  useEffect(() => {
    aui.thread.composer().setRunConfig({
      custom: {
        model: selection.model,
        reasoning_effort: selection.reasoningEffort,
      },
    });
  }, [aui, selection]);

  useEffect(() => {
    if (!remoteId) return;

    setPersistedSelections((current) => {
      if (
        current[remoteId]?.model === selection.model &&
        current[remoteId]?.reasoningEffort === selection.reasoningEffort
      ) {
        return current;
      }
      return { ...current, [remoteId]: selection };
    });
  }, [remoteId, selection]);

  useEffect(() => {
    if (typeof window === "undefined") return;

    try {
      if (Object.keys(persistedSelections).length === 0) {
        window.localStorage.removeItem(MODEL_SELECTION_STORAGE_KEY);
        return;
      }
      window.localStorage.setItem(
        MODEL_SELECTION_STORAGE_KEY,
        JSON.stringify(persistedSelections),
      );
    } catch {
      // The in-memory selection still applies when browser storage is blocked.
    }
  }, [persistedSelections]);

  const contextValue = useMemo<AgentModelSelectionState>(
    () => ({ selection, setSelection }),
    [selection, setSelection],
  );

  return (
    <AgentModelSelectionContext.Provider value={contextValue}>
      {children}
    </AgentModelSelectionContext.Provider>
  );
}

function ReadyAssistantRuntime({
  connection,
  children,
}: PropsWithChildren<{
  connection: {
    readonly agentServerUrl: string;
    readonly assistantId: string;
  };
}>) {
  const [listStatus, setListStatus] = useState<ThreadListRequestStatus>("idle");
  const onListStatusChange = useCallback(
    (status: ThreadListRequestStatus) => setListStatus(status),
    [],
  );
  const threadListAdapter = useMemo(
    () =>
      createRemoteThreadListAdapter({
        apiUrl: connection.agentServerUrl,
        assistantId: connection.assistantId,
        onListStatusChange,
      }),
    [connection.agentServerUrl, connection.assistantId, onListStatusChange],
  );
  const runtime = useStreamRuntime({
    apiUrl: connection.agentServerUrl,
    assistantId: connection.assistantId,
    unstable_threadListAdapter: threadListAdapter,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <MissingThreadTitleBackfill runtime={runtime} />
      <AgentModelSelectionProvider>
        <AssistantThreadListStatusProvider
          listStatus={listStatus}
          runtime={runtime}
        >
          {children}
        </AssistantThreadListStatusProvider>
      </AgentModelSelectionProvider>
    </AssistantRuntimeProvider>
  );
}

function MissingThreadTitleBackfill({
  runtime,
}: {
  runtime: ReturnType<typeof useStreamRuntime>;
}) {
  const activeThread = useAuiState((state) =>
    state.threads.threadItems.find(
      (thread) => thread.id === state.threads.mainThreadId,
    ),
  );
  const isLoading = useAuiState((state) => state.thread.isLoading);
  const isEmpty = useAuiState((state) => state.thread.isEmpty);
  const activeRemoteIdRef = useRef<string | undefined>(undefined);
  const failedRemoteIdRef = useRef<string | undefined>(undefined);
  const titleGenerationsRef = useRef(new Map<string, Promise<void>>());

  useEffect(() => {
    const remoteId = activeThread?.remoteId;
    if (activeRemoteIdRef.current !== remoteId) {
      activeRemoteIdRef.current = remoteId;
      failedRemoteIdRef.current = undefined;
    }

    if (
      !activeThread ||
      activeThread.status !== "regular" ||
      !remoteId ||
      activeThread.isRunning ||
      isLoading ||
      isEmpty ||
      hasThreadTitle(activeThread.title) ||
      failedRemoteIdRef.current === remoteId ||
      titleGenerationsRef.current.has(remoteId)
    ) {
      return;
    }

    const generation = runtime.threads
      .getItemById(activeThread.id)
      .generateTitle();
    titleGenerationsRef.current.set(remoteId, generation);
    void generation
      .catch(() => {
        if (activeRemoteIdRef.current === remoteId) {
          failedRemoteIdRef.current = remoteId;
        }
      })
      .finally(() => titleGenerationsRef.current.delete(remoteId));
  }, [activeThread, isEmpty, isLoading, runtime]);

  return null;
}

function AssistantThreadListStatusProvider({
  listStatus,
  runtime,
  children,
}: PropsWithChildren<{
  listStatus: ThreadListRequestStatus;
  runtime: ReturnType<typeof useStreamRuntime>;
}>) {
  const isLoading = useAuiState((state) => state.threads.isLoading);
  const isLoadingMore = useAuiState((state) => state.threads.isLoadingMore);
  const hasMore = useAuiState((state) => state.threads.hasMore);
  const reload = useCallback(() => runtime.threads.reload(), [runtime]);
  const contextValue = useMemo<AgentServerThreadListStatus>(
    () => ({
      status: listStatus,
      isLoading: isLoading || listStatus === "loading",
      isLoadingMore,
      hasMore,
      reload,
    }),
    [hasMore, isLoading, isLoadingMore, listStatus, reload],
  );

  return (
    <AgentServerThreadListContext.Provider value={contextValue}>
      {children}
    </AgentServerThreadListContext.Provider>
  );
}

export function MyAssistant() {
  return <Thread modelSelection={useAgentModelSelection()} />;
}

export function useAgentModelSelection(): AgentModelSelectionState {
  const context = useContext(AgentModelSelectionContext);
  if (!context) {
    throw new Error(
      "useAgentModelSelection must be used within MyAssistantProvider.",
    );
  }
  return context;
}

export function useAgentServerRuntime(): AgentServerRuntimeContextValue {
  const context = useContext(AgentServerRuntimeContext);
  if (!context) {
    throw new Error(
      "useAgentServerRuntime must be used within MyAssistantProvider.",
    );
  }

  return context;
}

export function useOptionalAgentServerRuntime():
  AgentServerRuntimeContextValue | undefined {
  return useContext(AgentServerRuntimeContext);
}

export function useThreadListStatus(): AgentServerThreadListStatus {
  const context = useContext(AgentServerThreadListContext);
  if (!context) {
    throw new Error(
      "useThreadListStatus must be used within MyAssistantProvider.",
    );
  }

  return context;
}
