import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import {
  AIMessage,
  HumanMessage,
  SystemMessage,
} from "@langchain/core/messages";
import { STREAM_CONTROLLER } from "@langchain/react";
import {
  type PropsWithChildren,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useAui, useAuiState } from "@assistant-ui/react";

import { createAgentServerClient } from "@/features/conversation/api/agent-server-client";
import { createAgentServerThreadListAdapter } from "@/features/conversation/api/agent-server-thread-list-adapter";
import {
  ConversationAvailabilityContext,
  type ConversationAvailability,
} from "@/features/conversation/runtime/conversation-availability";

export type ConversationRuntimeConfig = {
  readonly apiUrl: string;
  readonly assistantId: string;
};

type ConversationRuntimeBoundaryProps = PropsWithChildren<{
  readonly runtimeConfig?: ConversationRuntimeConfig;
  readonly availability: ConversationAvailability;
}>;

type ReadyConversationRuntimeProps = PropsWithChildren<{
  readonly runtimeConfig: ConversationRuntimeConfig;
  readonly availability: ConversationAvailability;
}>;

const ACTIVE_THREAD_STORAGE_KEY = "opendesign.active-conversation-thread";

function readActiveThreadId() {
  if (typeof window === "undefined") return undefined;

  try {
    const value = window.localStorage.getItem(ACTIVE_THREAD_STORAGE_KEY);
    return value && /^[A-Za-z0-9_-]{1,128}$/u.test(value) ? value : undefined;
  } catch {
    return undefined;
  }
}

function writeActiveThreadId(threadId: string | undefined) {
  if (typeof window === "undefined") return;

  try {
    if (threadId) {
      window.localStorage.setItem(ACTIVE_THREAD_STORAGE_KEY, threadId);
    } else {
      window.localStorage.removeItem(ACTIVE_THREAD_STORAGE_KEY);
    }
  } catch {
    // A blocked storage area must not prevent the assistant runtime from
    // rendering or switching threads.
  }
}

function ConversationNavigationRestore({ children }: PropsWithChildren) {
  const aui = useAui();
  const threadItems = useAuiState((state) => state.threads.threadItems);
  const mainThreadId = useAuiState((state) => state.threads.mainThreadId);
  const isThreadListLoading = useAuiState((state) => state.threads.isLoading);
  const [initialPersistedThreadId] = useState(readActiveThreadId);
  const persistedThreadId = useRef(initialPersistedThreadId);
  const restoreAttempted = useRef(initialPersistedThreadId === undefined);
  const restoringPersistedThread = useRef(false);

  useEffect(() => {
    // RemoteThreadList starts with an optimistic new thread. Wait for its
    // authoritative list before deciding whether the persisted selection is
    // still valid; otherwise the initial empty list would erase the choice.
    if (isThreadListLoading || restoreAttempted.current) return;
    if (threadItems.length === 0) return;

    const savedThreadId = persistedThreadId.current;
    restoreAttempted.current = true;
    const matchingItem = savedThreadId
      ? threadItems.find(
          (item) =>
            item.remoteId === savedThreadId || item.id === savedThreadId,
        )
      : undefined;

    if (matchingItem) {
      restoringPersistedThread.current = true;
      aui.threads.switchToThread(matchingItem.id);
    } else if (savedThreadId) {
      persistedThreadId.current = undefined;
      writeActiveThreadId(undefined);
    }
  }, [aui, isThreadListLoading, threadItems]);

  useEffect(() => {
    const currentItem = threadItems.find((item) => item.id === mainThreadId);
    if (restoringPersistedThread.current) {
      if (currentItem?.remoteId === persistedThreadId.current) {
        restoringPersistedThread.current = false;
      }
      return;
    }
    if (currentItem?.remoteId) {
      persistedThreadId.current = currentItem.remoteId;
      writeActiveThreadId(currentItem.remoteId);
    } else if (restoreAttempted.current) {
      // A user-triggered New Conversation intentionally clears the active
      // remote selection; the initial optimistic thread does not.
      persistedThreadId.current = undefined;
      writeActiveThreadId(undefined);
    }
  }, [mainThreadId, threadItems]);

  return children;
}

function ReadyConversationRuntime({
  runtimeConfig,
  availability,
  children,
}: ReadyConversationRuntimeProps) {
  const client = useMemo(
    () => createAgentServerClient(runtimeConfig.apiUrl),
    [runtimeConfig.apiUrl],
  );
  const threadListAdapter = useMemo(
    () => createAgentServerThreadListAdapter(client.threads),
    [client],
  );
  const runtime = useStreamRuntime({
    apiUrl: runtimeConfig.apiUrl,
    assistantId: runtimeConfig.assistantId,
    unstable_threadListAdapter: threadListAdapter,
    unstable_allowCancellation: true,
  });

  useEffect(() => {
    // The released LangChain runtime does not yet expose the in-place
    // `onRefetchThread` hook consumed by assistant-ui core. Bridge the
    // public reload action to the authoritative LangGraph state endpoint so
    // reconnect does not fall back to remounting the remote thread resource.
    // Keep the effect inert for lightweight test doubles and unavailable
    // runtime implementations; the real LangChain runtime always exposes
    // the threads client.
    if (!runtime.threads) return;
    // eslint-disable-next-line react-hooks/immutability
    runtime.threads.reloadMainThread = async () => {
      const threadState = runtime.thread.getState();
      const extras = threadState.extras as { stream?: unknown } | undefined;
      const stream = extras?.stream as
        | {
            disconnect?: () => Promise<void>;
            [STREAM_CONTROLLER]?: {
              rootStore: {
                getSnapshot: () => {
                  values: Record<string, unknown>;
                  messages: readonly unknown[];
                };
                setState: (
                  updater: (snapshot: {
                    values: Record<string, unknown>;
                    messages: readonly unknown[];
                  }) => Record<string, unknown>,
                ) => void;
              };
            };
          }
        | undefined;
      const threadId = threadState.metadata.remoteId ?? threadState.threadId;
      if (!threadId) return;

      // A failed LangGraph stream may still be marked loading while its
      // transport retry is settling. Stop that connection before applying
      // the authoritative snapshot; this does not append or start a run.
      if (threadState.isRunning) {
        runtime.thread.cancelRun();
        await stream?.disconnect?.();
      }
      const controller = stream?.[STREAM_CONTROLLER];
      if (!controller) return;

      const state = await client.threads.getState<{
        messages?: readonly unknown[];
      }>(threadId);
      const rawMessages = state.values?.messages;
      if (!Array.isArray(rawMessages)) return;
      const messages = rawMessages.map((message) => {
        if (!message || typeof message !== "object") {
          return new AIMessage({ content: "" });
        }
        const record = message as Record<string, unknown>;
        const id = typeof record.id === "string" ? record.id : undefined;
        const content =
          typeof record.content === "string" ? record.content : "";
        switch (record.type) {
          case "human":
            return new HumanMessage({ id, content });
          case "system":
            return new SystemMessage({ id, content });
          default:
            return new AIMessage({ id, content });
        }
      }) as Array<HumanMessage | SystemMessage | AIMessage>;
      controller.rootStore.setState((snapshot) => ({
        ...snapshot,
        values: { ...snapshot.values, messages: rawMessages },
        messages,
        isLoading: false,
        isThreadLoading: false,
        error: undefined,
      }));
      runtime.thread.reset(
        messages.flatMap((message) => {
          if (!message || typeof message !== "object") return [];
          const record = message as unknown as Record<string, unknown>;
          const type =
            typeof record._getType === "function"
              ? String((record._getType as () => unknown)())
              : record.type;
          const role =
            type === "human"
              ? "user"
              : type === "system"
                ? "system"
                : "assistant";
          const content =
            typeof record.content === "string" ? record.content : "";
          return [
            {
              id: typeof record.id === "string" ? record.id : undefined,
              role,
              content,
            } as const,
          ];
        }),
      );
    };

    // Keep the bridge on this runtime instance for in-flight UI callbacks.
    // Bootstrap readiness can replace the provider context before an
    // awaited retry continuation resumes; restoring here would send that
    // continuation back through assistant-ui's remount fallback.
  }, [client, runtime]);

  return (
    <ConversationAvailabilityContext value={availability}>
      <AssistantRuntimeProvider runtime={runtime}>
        {runtime.threads ? (
          <ConversationNavigationRestore>
            {children}
          </ConversationNavigationRestore>
        ) : (
          children
        )}
      </AssistantRuntimeProvider>
    </ConversationAvailabilityContext>
  );
}

export function ConversationRuntimeBoundary({
  runtimeConfig,
  availability,
  children,
}: ConversationRuntimeBoundaryProps) {
  if (!runtimeConfig) {
    return (
      <ConversationAvailabilityContext value={availability}>
        {children}
      </ConversationAvailabilityContext>
    );
  }

  return (
    <ReadyConversationRuntime
      key={`${runtimeConfig.apiUrl}|${runtimeConfig.assistantId}`}
      runtimeConfig={runtimeConfig}
      availability={availability}
    >
      {children}
    </ReadyConversationRuntime>
  );
}
