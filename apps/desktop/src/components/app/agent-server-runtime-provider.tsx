"use client";

import { AssistantRuntimeProvider, useAuiState } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";

import {
  useAgentServerLifecycle,
  type UseAgentServerLifecycleResult,
} from "@/hooks/use-agent-server-lifecycle";
import {
  createRemoteThreadListAdapter,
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

const AgentServerRuntimeContext = createContext<
  AgentServerRuntimeContextValue | undefined
>(undefined);

const AgentServerThreadListContext = createContext<
  AgentServerThreadListStatus | undefined
>(undefined);

export function AgentServerRuntimeProvider({ children }: PropsWithChildren) {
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
      <AssistantThreadListStatusProvider
        listStatus={listStatus}
        runtime={runtime}
      >
        {children}
      </AssistantThreadListStatusProvider>
    </AssistantRuntimeProvider>
  );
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

export function useAgentServerRuntime(): AgentServerRuntimeContextValue {
  const context = useContext(AgentServerRuntimeContext);
  if (!context) {
    throw new Error(
      "useAgentServerRuntime must be used within AgentServerRuntimeProvider.",
    );
  }

  return context;
}

export function useThreadListStatus(): AgentServerThreadListStatus {
  const context = useContext(AgentServerThreadListContext);
  if (!context) {
    throw new Error(
      "useThreadListStatus must be used within AgentServerRuntimeProvider.",
    );
  }

  return context;
}
