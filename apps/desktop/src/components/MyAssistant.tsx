"use client";
import { createToolUIToolkit } from "@/components/assistant-ui/elements/tool-ui/toolkit";
import { TodoToolUI } from "@/components/assistant-ui/elements/tool-ui/plan-tool-ui";
import { TaskToolUI } from "@/components/chat/task-presentation";

import {
  AssistantRuntimeProvider,
  AuiConfig,
  Tools,
  useAui,
  useAuiState,
  type Unstable_Mention,
  type AssistantRuntime,
} from "@assistant-ui/react";
import { Client } from "@langchain/langgraph-sdk";
import {
  getAgentServerFetch,
  disposeAgentServerFetch,
  abortAgentServerReads,
  observeAgentServerResponses,
} from "@/lib/agent-server/http-transport";
import {
  ThreadLoadCoordinator,
  type ThreadLoadPhase,
} from "@/lib/agent-server/thread-load-state";
import { ThreadLoadingContext } from "@/components/chat/thread-loading-context";
import { ThreadLoadBoundary } from "@/components/chat/thread-load-view";
import { useEndTaskRecovery } from "@/hooks/use-end-task-recovery";
import {
  hasSuccessfulThreadRefetch,
  useThreadRefetch,
} from "@/hooks/use-thread-refetch";
import { STREAM_CONTROLLER } from "@langchain/react";
import { usePackageSkillReferences } from "@/hooks/use-package-skill-references";
import { usePluginRuntime } from "@/components/plugins/plugins/plugin-runtime-provider";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import {
  useStreamRuntime,
  useLangChainInterrupts,
  useLangChainStream,
} from "@assistant-ui/react-langchain";
import {
  AttachmentInputContext,
  createChatAttachmentAdapter,
} from "@/hooks/use-chat-attachment-adapter";
import { AttachmentsClient } from "@/lib/api-server/attachments-client";
import { AttachmentControlClient } from "@/lib/agent-server/attachments-client";
import {
  ApprovalPresentation,
  getOwnedApprovalToolCallIds,
  type ApprovalTaskRuntime,
} from "@/components/chat/approval-presentation";
import {
  ChatTranscript,
  RootAssistantMessage,
  RootUserMessage,
  RunActivityHost,
  useRunActivityDisclosure,
} from "@/components/chat/run-activity-presentation";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  useLayoutEffect,
  useSyncExternalStore,
  type PropsWithChildren,
  type ComponentProps,
} from "react";

import {
  type ThreadComponents,
  type ThreadProps,
  type ComposerWebAccessState,
  ComposerCancelButton,
} from "@/components/assistant-ui/elements/thread.aui";
import { toast } from "@/components/ui/toast";
import { CreateWorkspaceDialog } from "@/components/chat/create-workspace-dialog";
import { useApiServerRuntime } from "@/components/api-server-provider";
import { PermissionProfileSelector } from "@/components/chat/permission-profile-selector";
import {
  WorkspacePreflightBar,
  type WorkspacePreflightBarProps,
} from "@/components/chat/workspace-preflight-bar";
import type { UseApiServerLifecycleResult } from "@/hooks/use-api-server-lifecycle";
import {
  useAgentServerLifecycle,
  type UseAgentServerLifecycleResult,
} from "@/hooks/use-agent-server-lifecycle";
import {
  useApplicationPermissionProfile,
  type ApplicationPermissionProfileController,
} from "@/hooks/use-application-permission-profile";
import {
  useWorkspaceCatalog,
  type UseWorkspaceCatalogResult,
} from "@/hooks/use-workspace-catalog";
import {
  useWorkspaceExecutionReadiness,
  type WorkspaceExecutionReadinessState,
} from "@/hooks/use-workspace-execution-readiness";
import {
  WorkspaceSelectionProvider,
  useWorkspaceSelection,
} from "@/hooks/use-workspace-selection";
import {
  createRemoteThreadListAdapter,
  hasThreadTitle,
  type ThreadListRequestStatus,
} from "@/lib/agent-server/thread-list-adapter";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import type { paths as AgentAttachmentPaths } from "@/lib/agent-server/attachments-contract.generated";
import {
  WorkspacesClient,
  WorkspacesClientError,
} from "@/lib/api-server/workspaces-client";
import type { WorkspaceSummary } from "@/lib/api-server/workspace-contract";
import {
  createWorkspaceSelectionStore,
  selectionFromWorkspace,
  type WorkspaceSelectionStore,
} from "@/lib/workspaces/workspace-selection-store";
import { evaluateWorkspaceSendGate } from "@/lib/workspaces/workspace-send-gate";
import {
  createWorkspaceRuntimeClient,
  type WorkspaceRuntimeClient,
} from "@/lib/agent-server/workspace-runtime-client";
import { createBrowserWorkspaceFixturePicker } from "@/lib/desktop/browser-workspace-fixture";

type AgentServerRuntimeContextValue = UseAgentServerLifecycleResult;

type WorkspaceRuntimeContextValue = {
  readonly api: UseApiServerLifecycleResult;
  readonly catalog: UseWorkspaceCatalogResult;
  readonly client: WorkspacesClient | null;
  readonly selectionStore: WorkspaceSelectionStore;
};

type WorkspaceExecutionRuntimeContextValue = {
  readonly state: WorkspaceExecutionReadinessState;
  readonly refresh: () => void;
  readonly exportChangeSet: () => Promise<void>;
  readonly abandonChangeSet: () => Promise<void>;
  readonly recoverChangeSet: () => Promise<void>;
};

const toolUIConfig = AuiConfig({
  tools: Tools({ toolkit: createToolUIToolkit({ TaskToolUI, TodoToolUI }) }),
});

export type AgentServerThreadListStatus = {
  readonly status: ThreadListRequestStatus;
  readonly isLoading: boolean;
  readonly isLoadingMore: boolean;
  readonly hasMore: boolean;
  readonly reload: () => Promise<void>;
  readonly loadMore: () => Promise<void>;
};

export type AgentModelId = NonNullable<
  AgentAttachmentPaths["/attachments/capabilities"]["get"]["parameters"]["query"]["model"]
>;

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
  model: "deepseek:deepseek-flash",
  reasoningEffort: "high",
};
const MODEL_REASONING_EFFORTS: Readonly<
  Record<AgentModelId, readonly AgentReasoningEffort[]>
> = {
  "deepseek:deepseek-flash": ["low", "high", "max"],
  "deepseek:deepseek-v4-pro": ["high", "max"],
  "openai:gpt-6-luna": ["low", "medium", "high", "xhigh", "max"],
  "openai:gpt-6.1-terra": ["low", "medium", "high", "xhigh", "max"],
};

const AgentServerRuntimeContext = createContext<
  AgentServerRuntimeContextValue | undefined
>(undefined);
const WorkspaceRuntimeContext = createContext<
  WorkspaceRuntimeContextValue | undefined
>(undefined);
const WorkspaceExecutionRuntimeContext = createContext<
  WorkspaceExecutionRuntimeContextValue | undefined
>(undefined);

const AgentServerThreadListContext = createContext<
  AgentServerThreadListStatus | undefined
>(undefined);
const AgentModelSelectionContext = createContext<
  AgentModelSelectionState | undefined
>(undefined);
const AgentWebAccessContext = createContext<ComposerWebAccessState | undefined>(
  undefined,
);
const ApplicationPermissionProfileContext = createContext<
  ApplicationPermissionProfileController | undefined
>(undefined);
const ApprovalTaskRuntimeContext = createContext<
  ApprovalTaskRuntime | undefined
>(undefined);
const WorkspaceComposerFooterContext = createContext<
  WorkspacePreflightBarProps | undefined
>(undefined);

function WorkspaceComposerFooter() {
  const props = useContext(WorkspaceComposerFooterContext);
  return props ? <WorkspacePreflightBar {...props} /> : null;
}

function PermissionProfileComposerAction() {
  const { state, setProfile, retry } = useApplicationPermissionProfileRuntime();
  return (
    <PermissionProfileSelector
      state={state}
      onSelect={setProfile}
      onRetry={retry}
    />
  );
}

function ActivityFooter(props: PropsWithChildren) {
  const taskRuntime = useContext(ApprovalTaskRuntimeContext);
  return (
    <ApprovalPresentation taskRuntime={taskRuntime}>
      {props.children}
    </ApprovalPresentation>
  );
}
const WORKSPACE_CONTENT_COMPONENTS = {};
const WORKSPACE_THREAD_COMPONENTS: ThreadComponents = {
  UserMessage: RootUserMessage,
  AssistantMessage: RootAssistantMessage,
  ViewportFooterInteraction: ActivityFooter,
  TranscriptFooter: RunActivityHost,
  ComposerActionBarLeading: PermissionProfileComposerAction,
  ComposerFooter: WorkspaceComposerFooter,
};

export function MyAssistantProvider({ children }: PropsWithChildren) {
  const lifecycle = useAgentServerLifecycle();
  const api = useApiServerRuntime();
  const [selectionStore] = useState(createWorkspaceSelectionStore);
  const client = useMemo(() => {
    if (api.state.phase !== "ready") return null;
    try {
      return new WorkspacesClient({
        apiServerUrl: api.state.connection.apiServerUrl,
        publicAccessToken: api.state.connection.publicAccessToken,
      });
    } catch {
      return null;
    }
  }, [api.state]);
  const catalog = useWorkspaceCatalog({
    client,
    enabled: api.state.phase === "ready",
  });
  const selectableWorkspaceIds = useMemo(
    () =>
      new Set(
        // Keep unavailable workspaces selectable for the explicit relink
        // recovery action. The send gate still rejects them until the API
        // reports an active workspace binding.
        catalog.listedWorkspaces.map((workspace) => workspace.id),
      ),
    [catalog.listedWorkspaces],
  );
  const workspaceRuntime = useMemo<WorkspaceRuntimeContextValue>(
    () => ({ api, catalog, client, selectionStore }),
    [api, catalog, client, selectionStore],
  );

  return (
    <AgentServerRuntimeContext.Provider value={lifecycle}>
      <WorkspaceRuntimeContext.Provider value={workspaceRuntime}>
        <WorkspaceSelectionProvider
          store={selectionStore}
          selectableWorkspaceIds={selectableWorkspaceIds}
        >
          {lifecycle.state.phase === "ready" ? (
            <ReadyAssistantRuntime
              connection={lifecycle.state.connection}
              selectionStore={selectionStore}
            >
              {children}
            </ReadyAssistantRuntime>
          ) : (
            children
          )}
        </WorkspaceSelectionProvider>
      </WorkspaceRuntimeContext.Provider>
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
  const mainThreadId = useAuiState((state) => state.threads.mainThreadId);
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
  const [webIntent, setWebIntent] = useState({
    threadId: mainThreadId,
    enabled: false,
  });
  // Reset on activation, including A → B → A, before descendants render.
  // A local thread acquiring its remote ID is still the same activation.
  if (webIntent.threadId !== mainThreadId) {
    setWebIntent({ threadId: mainThreadId, enabled: false });
  }
  const webEnabled = webIntent.threadId === mainThreadId && webIntent.enabled;
  const setWebEnabled = useCallback(
    (enabled: boolean) => setWebIntent({ threadId: mainThreadId, enabled }),
    [mainThreadId],
  );
  const webAccess = useMemo<ComposerWebAccessState>(
    () => ({ enabled: webEnabled, setEnabled: setWebEnabled }),
    [webEnabled, setWebEnabled],
  );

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
      <AgentWebAccessContext.Provider value={webAccess}>
        {children}
      </AgentWebAccessContext.Provider>
    </AgentModelSelectionContext.Provider>
  );
}

const subscribeNoController = () => () => {};
const noControllerSnapshot = () => null;

/** UI progress only. Messages, interrupts and task receipts retain their existing owners. */
export function ThreadLoadingRuntime({
  runtime,
  connection,
  taskRuntime,
  children,
}: PropsWithChildren<{
  runtime: AssistantRuntime;
  connection: AgentServerConnection;
  taskRuntime: ApprovalTaskRuntime;
}>) {
  const aui = useAui();
  const mainId = useAuiState((s) => s.threads.mainThreadId);
  const active = useAuiState((s) =>
    s.threads.threadItems.find((item) => item.id === s.threads.mainThreadId),
  );
  const runtimeHistoryLoading = useAuiState((s) => s.thread.isLoading);
  const stream = useLangChainStream();
  const controller = stream?.[STREAM_CONTROLLER];
  const controllerSnapshot = useSyncExternalStore(
    controller?.rootStore.subscribe ?? subscribeNoController,
    controller?.rootStore.getSnapshot ?? noControllerSnapshot,
    controller?.rootStore.getSnapshot ?? noControllerSnapshot,
  );
  const controllerThreadId = controllerSnapshot?.threadId;
  const historyLoading =
    runtimeHistoryLoading || controllerSnapshot?.isThreadLoading === true;
  const remoteId = active?.remoteId ?? undefined;
  const [load] = useState(() => new ThreadLoadCoordinator());
  useLayoutEffect(() => {
    load.setTimeoutHandler((targetId) => {
      let id = targetId === mainId ? remoteId : targetId;
      try {
        id = runtime.threads.getItemById(targetId).getState().remoteId || id;
      } catch {
        /* Remote metadata may still be loading. */
      }
      if (id) abortAgentServerReads(connection, id);
    });
  }, [load, connection, mainId, remoteId, runtime]);
  const state = useSyncExternalStore(
    load.subscribe,
    load.getSnapshot,
    load.getSnapshot,
  );
  // The official SDK treats state 404 as a creatable missing thread and resolves
  // hydration. A listed historical thread must instead use our common failure page.
  useLayoutEffect(
    () =>
      observeAgentServerResponses(connection, (response) => {
        const current = load.getSnapshot();
        if (
          current.phase !== "loading" ||
          !current.requiresRecovery ||
          current.targetId === "__new__"
        )
          return;
        let targetRemote =
          current.targetId === mainId ? remoteId : current.targetId;
        try {
          targetRemote =
            runtime.threads.getItemById(current.targetId).getState().remoteId ||
            targetRemote;
        } catch {
          /* Remote IDs can precede adapter metadata. */
        }
        if (
          targetRemote &&
          response.method === "GET" &&
          response.path ===
            `/threads/${encodeURIComponent(targetRemote)}/state` &&
          response.status >= 400
        ) {
          load.report(current.attempt, "history", "failed", "history");
          abortAgentServerReads(connection, targetRemote);
        }
      }),
    [connection, load, mainId, remoteId, runtime],
  );
  const requested = useRef<string | null>(null);
  const seenMain = useRef<string | null>(null);
  const checkpoint = useRef({
    attempt: 0,
    phase: "loading" as ThreadLoadPhase,
  });
  const refreshing = useRef<number | null>(null);
  const historyPromise =
    controller?.hydrationPromise ?? stream?.hydrationPromise;
  const historyRefetched = hasSuccessfulThreadRefetch(stream);
  const historyDone = useRef<{
    attempt: number;
    promise: Promise<void> | undefined;
  } | null>(null);
  const refetchThread = useThreadRefetch({
    stream,
    remoteId,
    runtime,
    connection,
  });
  const refreshHistory = useCallback(
    async (attempt: number) => {
      refreshing.current = attempt;
      try {
        await refetchThread();
        if (
          load.getSnapshot().attempt !== attempt ||
          load.getSnapshot().targetId !== mainId
        )
          return;
        historyDone.current = { attempt, promise: historyPromise };
        load.report(attempt, "history", "ready");
      } catch {
        load.report(attempt, "history", "failed", "history");
        throw new Error("Thread state refresh failed.");
      } finally {
        if (refreshing.current === attempt) refreshing.current = null;
      }
    },
    [refetchThread, mainId, historyPromise, load],
  );
  const scopedTaskRuntime = useMemo<ApprovalTaskRuntime>(
    () => ({
      ...taskRuntime,
      refresh: () => refreshHistory(load.getSnapshot().attempt),
    }),
    [taskRuntime, refreshHistory, load],
  );
  const interruptedLoads = useRef(new Set<string>());
  const recovery = useEndTaskRecovery({
    threadId: mainId,
    remoteId,
    taskRuntime,
    revision: state.attempt,
    enabled: state.targetId === mainId && state.phase !== "failed",
  });
  const recoveryRef = useRef(recovery.state);
  useLayoutEffect(() => {
    recoveryRef.current = recovery.state;
  }, [recovery.state]);
  const reportGroup = useCallback(() => {
    const current = load.getSnapshot();
    const receipt = recoveryRef.current;
    const phase =
      receipt === "failed"
        ? "failed"
        : receipt === "loading" ||
            checkpoint.current.attempt !== current.attempt
          ? "loading"
          : checkpoint.current.phase;
    load.report(current.attempt, "approval", phase, "approval");
  }, [load]);
  const reportApproval = useCallback(
    (threadId: string, phase: ThreadLoadPhase) => {
      const current = load.getSnapshot();
      if (threadId !== current.targetId) return;
      checkpoint.current = { attempt: current.attempt, phase };
      reportGroup();
    },
    [load, reportGroup],
  );
  useEffect(() => {
    reportGroup();
  }, [recovery.state, reportGroup]);
  useLayoutEffect(() => {
    if (
      requested.current &&
      requested.current !== mainId &&
      requested.current !== remoteId
    )
      return;
    if (seenMain.current !== mainId) {
      seenMain.current = mainId;
      if (requested.current) {
        requested.current = null;
        load.bindTarget(mainId, active?.title || "新对话");
      } else load.begin(mainId, active?.title || "新对话", Boolean(remoteId));
    }
  }, [mainId, remoteId, active?.title, load]);
  useEffect(() => {
    if (
      state.targetId !== mainId ||
      !state.requiresRecovery ||
      refreshing.current === state.attempt
    )
      return;
    let current = true;
    if (
      stream?.threadId !== remoteId ||
      (controllerThreadId !== undefined && controllerThreadId !== remoteId)
    )
      return;
    if (
      historyRefetched ||
      (historyDone.current?.attempt === state.attempt &&
        historyDone.current.promise === historyPromise)
    ) {
      load.report(
        state.attempt,
        "history",
        historyLoading ? "loading" : "ready",
      );
    } else if (historyPromise) {
      void historyPromise.then(
        () => {
          if (!current) return;
          historyDone.current = {
            attempt: state.attempt,
            promise: historyPromise,
          };
          load.report(
            state.attempt,
            "history",
            historyLoading ? "loading" : "ready",
          );
        },
        () => {
          if (current)
            load.report(state.attempt, "history", "failed", "history");
        },
      );
    }
    return () => {
      current = false;
    };
  }, [
    mainId,
    remoteId,
    stream?.threadId,
    controllerThreadId,
    historyPromise,
    historyRefetched,
    historyLoading,
    state.attempt,
    state.requiresRecovery,
    state.targetId,
    load,
  ]);
  const selectThread = useCallback(
    async (id: string) => {
      if (remoteId && load.getSnapshot().phase === "loading")
        interruptedLoads.current.add(remoteId);
      if (remoteId && load.getSnapshot().phase === "loading")
        abortAgentServerReads(connection, remoteId);
      let title = "对话";
      try {
        title = runtime.threads.getItemById(id).getState().title || title;
      } catch {
        /* Unlisted remote IDs are fetched by the official adapter. */
      }
      requested.current = id;
      const attempt = load.begin(id, title, true);
      if (id === mainId || id === remoteId) {
        requested.current = null;
        load.bindTarget(mainId, title);
      }
      try {
        await aui.threads().switchToThread(id, { unarchive: false });
      } catch {
        load.report(attempt, "history", "failed", "navigation");
      }
    },
    [aui, connection, load, runtime, mainId, remoteId],
  );
  const newThread = useCallback(async () => {
    if (remoteId && load.getSnapshot().phase === "loading")
      interruptedLoads.current.add(remoteId);
    if (remoteId && load.getSnapshot().phase === "loading")
      abortAgentServerReads(connection, remoteId);
    requested.current = "__new__";
    const attempt = load.begin("__new__", "新对话", true);
    try {
      await aui.threads().switchToNewThread();
      if (load.getSnapshot().attempt !== attempt) return;
      const id = runtime.threads.getState().mainThreadId;
      requested.current = null;
      seenMain.current = id;
      load.begin(id, "新对话", false);
    } catch {
      load.report(attempt, "history", "failed", "navigation");
    }
  }, [aui, connection, load, runtime, remoteId]);
  useLayoutEffect(() => {
    if (
      state.targetId !== mainId ||
      !remoteId ||
      stream?.threadId !== remoteId ||
      (controllerThreadId !== undefined && controllerThreadId !== remoteId) ||
      !interruptedLoads.current.has(remoteId)
    )
      return;
    interruptedLoads.current.delete(remoteId);
    void refreshHistory(state.attempt).catch(() => undefined);
  }, [
    state.targetId,
    state.attempt,
    mainId,
    remoteId,
    stream?.threadId,
    controllerThreadId,
    refreshHistory,
  ]);
  const retry = useCallback(() => {
    const current = load.getSnapshot();
    if (current.targetId === "__new__") {
      void newThread();
      return;
    }
    if (
      current.error === "navigation" ||
      (current.targetId !== mainId && current.targetId !== remoteId)
    ) {
      void selectThread(current.targetId);
      return;
    }
    const attempt = load.begin(
      mainId,
      active?.title || "新对话",
      Boolean(remoteId),
    );
    if (current.error !== "history" && current.error !== "timeout") return;
    void refreshHistory(attempt).catch(() => undefined);
  }, [
    load,
    mainId,
    remoteId,
    active?.title,
    selectThread,
    newThread,
    refreshHistory,
  ]);
  const loadLifetime = useRef({ generation: 0 });
  useEffect(() => {
    const lifetime = loadLifetime.current;
    const generation = ++lifetime.generation;
    return () => {
      queueMicrotask(() => {
        if (lifetime.generation === generation) load.dispose();
      });
    };
  }, [load]);
  return (
    <ThreadLoadingContext.Provider
      value={{
        state,
        attempt: state.attempt,
        requiresRecovery: state.requiresRecovery,
        reportApproval,
        recovery,
        selectThread,
        newThread,
        retry,
      }}
    >
      <ApprovalTaskRuntimeContext.Provider value={scopedTaskRuntime}>
        {children}
      </ApprovalTaskRuntimeContext.Provider>
    </ThreadLoadingContext.Provider>
  );
}

function ReadyAssistantRuntime({
  connection: receivedConnection,
  selectionStore,
  children,
}: PropsWithChildren<{
  connection: AgentServerConnection;
  readonly selectionStore: WorkspaceSelectionStore;
}>) {
  const { agentServerUrl, assistantId, uiAccessToken } = receivedConnection;
  const connection = useMemo(
    () => ({ agentServerUrl, assistantId, uiAccessToken }),
    [agentServerUrl, assistantId, uiAccessToken],
  );
  const apiRuntime = useApiServerRuntime();
  const apiConnection =
    apiRuntime.state.phase === "ready"
      ? apiRuntime.state.connection
      : undefined;
  const attachmentController = useMemo(
    () =>
      apiConnection
        ? createChatAttachmentAdapter({
            api: new AttachmentsClient(apiConnection),
            control: new AttachmentControlClient(connection),
          })
        : undefined,
    [apiConnection, connection],
  );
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
        uiAccessToken: connection.uiAccessToken,
        selection: selectionStore,
        onListStatusChange,
      }),
    [
      connection.agentServerUrl,
      connection.assistantId,
      connection.uiAccessToken,
      onListStatusChange,
      selectionStore,
    ],
  );
  const defaultHeaders = useMemo(
    () => ({ Authorization: `Bearer ${connection.uiAccessToken}` }),
    [connection.uiAccessToken],
  );
  const agentFetch = useMemo(
    () => getAgentServerFetch(connection),
    [connection],
  );
  const streamClient = useMemo(
    () =>
      new Client({
        apiUrl: connection.agentServerUrl,
        defaultHeaders,
        callerOptions: { fetch: agentFetch },
      }),
    [connection.agentServerUrl, defaultHeaders, agentFetch],
  );
  const transportLifetime = useRef({ generation: 0, fetch: agentFetch });
  useEffect(() => {
    const lifetime = transportLifetime.current;
    lifetime.fetch = agentFetch;
    const generation = ++lifetime.generation;
    return () => {
      queueMicrotask(() => {
        if (lifetime.fetch !== agentFetch || lifetime.generation === generation)
          disposeAgentServerFetch(connection);
      });
    };
  }, [agentFetch, connection]);
  const runtime = useStreamRuntime({
    apiUrl: connection.agentServerUrl,
    assistantId: connection.assistantId,
    defaultHeaders,
    client: streamClient,
    fetch: agentFetch,
    unstable_threadListAdapter: threadListAdapter,
    adapters: { attachments: attachmentController?.adapter },
  });
  const taskRuntime = useMemo<ApprovalTaskRuntime>(() => {
    const client = createPluginAgentClient(connection);
    return {
      endTask: client.endTask,
      readEndTask: client.readEndTask,
      refresh: () => runtime.threads.reloadMainThread(),
    };
  }, [connection, runtime]);
  useEffect(() => {
    attachmentController?.bindRuntime(runtime);
    const unsubscribe = runtime.threads.subscribe(() =>
      attachmentController?.abortPending(),
    );
    return () => {
      unsubscribe();
      attachmentController?.dispose();
    };
  }, [runtime, attachmentController]);

  return (
    <AssistantRuntimeProvider runtime={runtime} config={toolUIConfig}>
      <ApprovalTaskRuntimeContext.Provider value={taskRuntime}>
        <ThreadLoadingRuntime
          runtime={runtime}
          connection={connection}
          taskRuntime={taskRuntime}
        >
          <AttachmentInputContext.Provider value={attachmentController}>
            <ApplicationPermissionProfileRuntimeProvider>
              <WorkspaceExecutionRuntimeProvider connection={connection}>
                <MissingThreadTitleBackfill runtime={runtime} />
                <AgentModelSelectionProvider>
                  <AssistantThreadListStatusProvider
                    listStatus={listStatus}
                    runtime={runtime}
                  >
                    {children}
                  </AssistantThreadListStatusProvider>
                </AgentModelSelectionProvider>
              </WorkspaceExecutionRuntimeProvider>
            </ApplicationPermissionProfileRuntimeProvider>
          </AttachmentInputContext.Provider>
        </ThreadLoadingRuntime>
      </ApprovalTaskRuntimeContext.Provider>
    </AssistantRuntimeProvider>
  );
}

function ApplicationPermissionProfileRuntimeProvider({
  children,
}: PropsWithChildren) {
  const controller = useApplicationPermissionProfile();
  return (
    <ApplicationPermissionProfileContext.Provider value={controller}>
      {children}
    </ApplicationPermissionProfileContext.Provider>
  );
}

function WorkspaceExecutionRuntimeProvider({
  connection,
  children,
}: PropsWithChildren<{
  readonly connection: AgentServerConnection;
}>) {
  const { selection } = useWorkspaceSelection();
  const activeThreadId = useAuiState((state) => {
    const active = state.threads.threadItems.find(
      (thread) => thread.id === state.threads.mainThreadId,
    );
    return active?.remoteId ?? null;
  });
  const workspaceRuntimeClient = useMemo<WorkspaceRuntimeClient>(
    () => createWorkspaceRuntimeClient({ connection }),
    [connection],
  );
  const { state: executionReadiness, refresh: refreshExecutionReadiness } =
    useWorkspaceExecutionReadiness({
      connection,
      workspaceId: selection?.workspaceId ?? null,
      workspaceBindingVersion: selection?.workspaceBindingVersion ?? null,
      threadId: activeThreadId,
      client: workspaceRuntimeClient,
    });
  const requireChangeSetAction = useCallback(() => {
    const readiness = executionReadiness.readiness;
    if (!selection || !readiness?.changeSetId) return null;
    return {
      client: workspaceRuntimeClient,
      workspaceId: selection.workspaceId,
      changeSetId: readiness.changeSetId,
    };
  }, [executionReadiness.readiness, workspaceRuntimeClient, selection]);
  const exportChangeSet = useCallback(async () => {
    const action = requireChangeSetAction();
    if (!action) return;
    const { blob, filename } = await action.client.exportChangeSet(
      action.workspaceId,
      action.changeSetId,
    );
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    link.click();
    globalThis.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
  }, [requireChangeSetAction]);
  const abandonChangeSet = useCallback(async () => {
    const action = requireChangeSetAction();
    if (!action) return;
    await action.client.abandonChangeSet(
      action.workspaceId,
      action.changeSetId,
    );
    refreshExecutionReadiness();
  }, [refreshExecutionReadiness, requireChangeSetAction]);
  const recoverChangeSet = useCallback(async () => {
    const action = requireChangeSetAction();
    if (!action) return;
    await action.client.recoverChangeSet(
      action.workspaceId,
      action.changeSetId,
    );
    refreshExecutionReadiness();
  }, [refreshExecutionReadiness, requireChangeSetAction]);
  const value = useMemo<WorkspaceExecutionRuntimeContextValue>(
    () => ({
      state: executionReadiness,
      refresh: refreshExecutionReadiness,
      exportChangeSet,
      abandonChangeSet,
      recoverChangeSet,
    }),
    [
      abandonChangeSet,
      executionReadiness,
      exportChangeSet,
      refreshExecutionReadiness,
      recoverChangeSet,
    ],
  );

  return (
    <WorkspaceExecutionRuntimeContext.Provider value={value}>
      {children}
    </WorkspaceExecutionRuntimeContext.Provider>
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
  const loadMore = useCallback(() => runtime.threads.loadMore(), [runtime]);
  const contextValue = useMemo<AgentServerThreadListStatus>(
    () => ({
      status: listStatus,
      isLoading: isLoading || listStatus === "loading",
      isLoadingMore,
      hasMore,
      reload,
      loadMore,
    }),
    [hasMore, isLoading, isLoadingMore, listStatus, loadMore, reload],
  );

  return (
    <AgentServerThreadListContext.Provider value={contextValue}>
      {children}
    </AgentServerThreadListContext.Provider>
  );
}

export async function cancelActiveAgentRun(
  runs: Pick<Client["runs"], "list" | "cancel">,
  threadId: string,
  signal: AbortSignal,
): Promise<void> {
  const uuid =
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u;
  if (!uuid.test(threadId)) throw new Error("RUN_CANCEL_UNCONFIRMED");
  for (const status of ["running", "pending"] as const) {
    signal.throwIfAborted();
    const active = await runs.list(threadId, { status, limit: 2, signal });
    signal.throwIfAborted();
    if (!Array.isArray(active) || active.length > 1)
      throw new Error("RUN_CANCEL_UNCONFIRMED");
    if (!active.length) continue;
    const run = active[0]!;
    if (
      run.thread_id !== threadId ||
      run.status !== status ||
      !uuid.test(run.run_id)
    )
      throw new Error("RUN_CANCEL_UNCONFIRMED");
    await runs.cancel(threadId, run.run_id, true, "interrupt", { signal });
    return;
  }
}

function AgentRunCancel() {
  const { state } = useAgentServerRuntime();
  const connection = state.phase === "ready" ? state.connection : undefined;
  const stream = useLangChainStream();
  const controller = stream?.[STREAM_CONTROLLER];
  const threadId = useAuiState(
    (snapshot) =>
      snapshot.threads.threadItems.find(
        (item) => item.id === snapshot.threads.mainThreadId,
      )?.remoteId,
  );
  const client = useMemo(
    () =>
      connection
        ? new Client({
            apiUrl: connection.agentServerUrl,
            defaultHeaders: {
              Authorization: `Bearer ${connection.uiAccessToken}`,
            },
            callerOptions: { fetch: getAgentServerFetch(connection) },
          })
        : undefined,
    [connection],
  );
  const pending = useRef<AbortController | null>(null);
  const [stopping, setStopping] = useState(false);
  useEffect(() => () => pending.current?.abort(), [connection, threadId]);
  return (
    <ComposerCancelButton
      disabled={stopping || !client || !threadId}
      aria-busy={stopping}
      onClick={(event) => {
        event.preventDefault();
        if (
          pending.current ||
          !client ||
          !threadId ||
          controller?.rootStore.getSnapshot().threadId !== threadId
        )
          return;
        const abort = new AbortController();
        pending.current = abort;
        setStopping(true);
        const timer = setTimeout(() => abort.abort("timeout"), 15_000);
        void (async () => {
          try {
            // The installed v2 SDK does not retain the physical Run ID after
            // input.respond. Read the authoritative active Run before stopping
            // the official runtime; never infer cancellation from local idle.
            await cancelActiveAgentRun(client.runs, threadId, abort.signal);
            if (
              !abort.signal.aborted &&
              controller.rootStore.getSnapshot().threadId === threadId
            )
              await stream?.stop({ cancel: false });
          } catch {
            if (!abort.signal.aborted || abort.signal.reason === "timeout")
              toast.add({
                title: "停止请求未确认",
                description: "请稍后重试。",
                type: "error",
              });
          } finally {
            clearTimeout(timer);
            if (pending.current === abort) pending.current = null;
            setStopping(false);
          }
        })();
      }}
    />
  );
}

export function MyAssistant() {
  const modelSelection = useAgentModelSelection();
  const webAccess = useAgentWebAccess();
  const disclosure = useRunActivityDisclosure();
  const rawInterrupts = useLangChainInterrupts();
  const messages = useAuiState((state) => state.thread.messages);
  const ownedToolCallIds = useMemo(
    () => getOwnedApprovalToolCallIds(rawInterrupts, messages),
    [rawInterrupts, messages],
  );
  const components = useMemo<ThreadComponents>(
    () => ({
      ...WORKSPACE_THREAD_COMPONENTS,
      ComposerCancel: AgentRunCancel,
      AssistantMessageProps: {
        disclosure,
        contentComponents: WORKSPACE_CONTENT_COMPONENTS,
        externallyOwnedToolCallIds: ownedToolCallIds,
      } satisfies ComponentProps<typeof RootAssistantMessage>,
      UserMessageProps: {
        disclosure,
        contentComponents: WORKSPACE_CONTENT_COMPONENTS,
        externallyOwnedToolCallIds: ownedToolCallIds,
      } satisfies ComponentProps<typeof RootUserMessage>,
      TranscriptFooterProps: {
        disclosure,
      } satisfies ComponentProps<typeof RunActivityHost>,
    }),
    [disclosure, ownedToolCallIds],
  );
  const { api, catalog, client } = useWorkspaceRuntime();
  const { state: apiState, retry: retryApi } = api;
  const { state: agentState, retry: retryAgent } = useAgentServerRuntime();
  const references = useComposerReferenceItems(
    agentState.phase === "ready" ? agentState.connection : undefined,
  );
  const { selection, selectWorkspace, reset } = useWorkspaceSelection();
  const browserWorkspacePicker = useMemo(
    () =>
      process.env.NODE_ENV === "development" &&
      process.env.NEXT_PUBLIC_BROWSER_DEV === "1"
        ? createBrowserWorkspaceFixturePicker()
        : undefined,
    [],
  );
  const activeWorkspace = selection
    ? (catalog.byId.get(selection.workspaceId) ?? null)
    : null;
  const workspaceExecutionRuntime = useWorkspaceExecutionRuntime();
  const permissionProfile = useApplicationPermissionProfileRuntime();
  const sendGate = evaluateWorkspaceSendGate({
    apiState,
    agentState,
    selection,
    workspace: activeWorkspace,
    execution:
      workspaceExecutionRuntime.state.phase === "ready"
        ? workspaceExecutionRuntime.state.readiness
        : null,
    permissionProfile: permissionProfile.state,
  });
  const [dialogOpen, setDialogOpen] = useState(false);
  const [workspaceToRelink, setWorkspaceToRelink] =
    useState<WorkspaceSummary | null>(null);

  const openCreateWorkspace = useCallback(() => {
    setWorkspaceToRelink(null);
    setDialogOpen(true);
  }, []);
  const openRelinkWorkspace = useCallback(() => {
    if (!activeWorkspace) return;
    setWorkspaceToRelink(activeWorkspace);
    setDialogOpen(true);
  }, [activeWorkspace]);
  const requireClient = useCallback(() => {
    if (!client) throw new WorkspacesClientError("apiUnavailable");
    return client;
  }, [client]);
  const createManaged = useCallback(
    async (request: { name: string }) => {
      const created = await requireClient().createManagedWorkspace(request);
      await catalog.reload();
      return created;
    },
    [catalog, requireClient],
  );
  const createLinked = useCallback(
    async (request: { folderIntentId: string }) => {
      const created = await requireClient().createLinkedWorkspace(request);
      await catalog.reload();
      return created;
    },
    [catalog, requireClient],
  );
  const relinkWorkspace = useCallback(
    async (request: { workspaceId: string; folderIntentId: string }) => {
      const updated = await requireClient().relinkWorkspace(
        request.workspaceId,
        request.folderIntentId,
      );
      await catalog.reload();
      return updated;
    },
    [catalog, requireClient],
  );
  const afterCreate = useCallback(
    (workspace: Parameters<typeof selectionFromWorkspace>[0]) => {
      selectWorkspace(selectionFromWorkspace(workspace));
    },
    [selectWorkspace],
  );
  const reloadWorkspaceForReselection = useCallback(() => {
    reset();
    void catalog.reload().catch(() => undefined);
  }, [catalog, reset]);
  const selectComposerWorkspace = useCallback(
    (workspace: WorkspaceSummary) =>
      selectWorkspace(selectionFromWorkspace(workspace)),
    [selectWorkspace],
  );
  const retryApiFromComposer = useCallback(() => {
    void retryApi().catch(() => undefined);
  }, [retryApi]);
  const retryAgentFromComposer = useCallback(() => {
    void retryAgent().catch(() => undefined);
  }, [retryAgent]);
  const workspaceComposerFooter = useMemo<WorkspacePreflightBarProps>(
    () => ({
      workspaces: catalog.listedWorkspaces,
      selection,
      gate: sendGate,
      onSelect: selectComposerWorkspace,
      onCreateWorkspace: openCreateWorkspace,
      onRetryApi: retryApiFromComposer,
      onRetryAgent: retryAgentFromComposer,
      onRelink: openRelinkWorkspace,
      onReloadWorkspace: reloadWorkspaceForReselection,
    }),
    [
      catalog.listedWorkspaces,
      openCreateWorkspace,
      openRelinkWorkspace,
      reloadWorkspaceForReselection,
      retryAgentFromComposer,
      retryApiFromComposer,
      selectComposerWorkspace,
      sendGate,
      selection,
    ],
  );

  return (
    <>
      <WorkspaceComposerFooterContext.Provider value={workspaceComposerFooter}>
        <ThreadLoadBoundary>
          <ChatTranscript
            disclosure={disclosure}
            externallyOwnedToolCallIds={ownedToolCallIds}
            {...references}
            modelSelection={modelSelection}
            webAccess={webAccess}
            components={components}
            sendDisabledReason={sendGate.allowed ? undefined : sendGate.reason}
          />
        </ThreadLoadBoundary>
      </WorkspaceComposerFooterContext.Provider>
      <CreateWorkspaceDialog
        open={dialogOpen}
        onOpenChange={(nextOpen) => {
          setDialogOpen(nextOpen);
          if (!nextOpen) setWorkspaceToRelink(null);
        }}
        onCreateManaged={createManaged}
        onCreateLinked={createLinked}
        onRelink={relinkWorkspace}
        workspaceToRelink={workspaceToRelink}
        onCreated={afterCreate}
        onExistingWorkspaceId={async (id) => {
          const workspace = await requireClient().setWorkspaceListed(id, true);
          await catalog.reload(true);
          afterCreate(workspace);
        }}
        pickFolder={browserWorkspacePicker}
      />
    </>
  );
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

export function useAgentWebAccess(): ComposerWebAccessState {
  const context = useContext(AgentWebAccessContext);
  if (!context) {
    throw new Error(
      "useAgentWebAccess must be used within MyAssistantProvider.",
    );
  }
  return context;
}

function useApplicationPermissionProfileRuntime(): ApplicationPermissionProfileController {
  const context = useContext(ApplicationPermissionProfileContext);
  if (!context) {
    throw new Error(
      "useApplicationPermissionProfileRuntime must be used within MyAssistantProvider.",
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

export function useWorkspaceRuntime(): WorkspaceRuntimeContextValue {
  const context = useContext(WorkspaceRuntimeContext);
  if (!context) {
    throw new Error(
      "useWorkspaceRuntime must be used within MyAssistantProvider.",
    );
  }
  return context;
}

export function useOptionalWorkspaceExecutionRuntime():
  WorkspaceExecutionRuntimeContextValue | undefined {
  return useContext(WorkspaceExecutionRuntimeContext);
}

export function useWorkspaceExecutionRuntime(): WorkspaceExecutionRuntimeContextValue {
  const context = useContext(WorkspaceExecutionRuntimeContext);
  if (!context) {
    throw new Error(
      "useWorkspaceExecutionRuntime must be used within MyAssistantProvider.",
    );
  }
  return context;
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

/** App catalog projection only; composer text and sending remain owned by assistant-ui. */
export function useComposerReferenceItems(
  connection?: AgentServerConnection,
): Pick<
  ThreadProps,
  | "skillItems"
  | "pluginItems"
  | "skillsLoading"
  | "pluginsLoading"
  | "skillsError"
  | "pluginsError"
  | "onRefreshReferences"
> {
  const skills = usePackageSkillReferences(connection);
  const { state: plugins, refresh: refreshPlugins } = usePluginRuntime();
  const refreshSkillReferences = skills.refresh;
  useEffect(() => {
    void refreshSkillReferences();
  }, [plugins, refreshSkillReferences]);
  const [toolsSnapshot, setToolsSnapshot] = useState<{
    connection: AgentServerConnection;
    source: typeof plugins;
    items: Unstable_Mention[];
    failed: boolean;
  }>();
  useEffect(() => {
    if (!connection || plugins.phase !== "ready") return;
    let active = true;
    const client = createPluginAgentClient(connection);
    void Promise.allSettled(
      plugins.plugins.map(
        async (plugin): Promise<Unstable_Mention | undefined> => {
          if (!plugin.enabled) return;
          const [catalog, preferences] = await Promise.all([
            client.tools(plugin.packageId),
            client.preferences(plugin.packageId),
          ]);
          if (
            !catalog?.tools.some(
              (tool) =>
                preferences.tools.find(
                  (item) =>
                    item.nativeToolName === tool.name &&
                    item.semanticFingerprint === tool.semanticFingerprint,
                )?.permission !== "disabled",
            )
          )
            return;
          return {
            id: plugin.packageId,
            type: "plugin",
            label: /[\]\r\n]/u.test(plugin.displayName)
              ? plugin.packageId
              : plugin.displayName,
            description:
              plugin.description ??
              plugin.presentation.description ??
              undefined,
            icon: plugin.packageId,
          };
        },
      ),
    ).then((results) => {
      if (!active) return;
      setToolsSnapshot({
        connection,
        source: plugins,
        items: results.flatMap((result) =>
          result.status === "fulfilled" && result.value ? [result.value] : [],
        ),
        failed: results.some((result) => result.status === "rejected"),
      });
    });
    return () => {
      active = false;
    };
  }, [connection, plugins]);
  const current =
    toolsSnapshot?.connection === connection &&
    toolsSnapshot?.source === plugins
      ? toolsSnapshot
      : undefined;
  const skillItems = useMemo(
    (): Unstable_Mention[] =>
      skills.phase === "ready" && skills.agentPhase === "ready"
        ? skills.entries
            .filter((entry) => entry.synced && entry.enabled)
            .map((entry) => ({
              id: entry.id,
              type: "skill",
              label: /[\]\r\n]/u.test(entry.name) ? entry.id : entry.name,
              description: entry.description,
              icon: "skill",
            }))
        : [],
    [skills.entries, skills.phase, skills.agentPhase],
  );
  const refreshSkills = skills.refresh;
  const onRefreshReferences = useCallback(async () => {
    await Promise.allSettled([refreshSkills(), refreshPlugins()]);
  }, [refreshSkills, refreshPlugins]);
  return {
    skillItems,
    pluginItems: current?.items ?? [],
    skillsLoading: skills.phase === "loading",
    pluginsLoading:
      plugins.phase === "loading" ||
      (!!connection && plugins.phase === "ready" && !current),
    skillsError:
      skills.phase === "failed" || skills.agentPhase === "failed"
        ? "技能目录暂不可用，请重新打开重试"
        : undefined,
    pluginsError:
      plugins.phase === "failed" || current?.failed
        ? "部分插件目录暂不可用，请重新打开重试"
        : undefined,
    onRefreshReferences,
  };
}
