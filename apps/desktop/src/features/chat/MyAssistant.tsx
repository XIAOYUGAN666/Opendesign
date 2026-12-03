"use client";
import {
  UserInputDraftsContext,
  UserInputPresentation,
  type UserInputDrafts,
} from "./components/user-input-presentation";
import { createToolUIToolkit } from "@/components/assistant-ui/elements/tool-ui/toolkit";
import { TodoToolUI } from "@/components/assistant-ui/elements/tool-ui/plan-tool-ui";
import { TaskToolUI } from "@/features/chat/components/task-presentation";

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
} from "@/lib/backend/transport/http-transport";
import {
  ThreadLoadCoordinator,
  type ThreadLoadPhase,
} from "@/features/chat/threads/thread-load-state";
import { ThreadLoadingContext } from "@/features/chat/components/thread-loading-context";
import { ThreadLoadBoundary } from "@/features/chat/components/thread-load-view";
import { useEndTaskRecovery } from "@/features/chat/hooks/use-end-task-recovery";
import { useRootPause } from "@/features/chat/hooks/use-root-pause";
import {
  ComposerRunControlContext,
  type ComposerRunControls,
} from "@/components/assistant-ui/elements/composer";
import {
  hasSuccessfulThreadRefetch,
  useThreadRefetch,
} from "@/features/chat/hooks/use-thread-refetch";
import { STREAM_CONTROLLER } from "@langchain/react";
import { usePackageSkillReferences } from "@/features/plugins/hooks/use-package-skill-references";
import { usePluginRuntime } from "@/features/plugins/components/plugins/plugin-runtime-provider";
import {
  createPluginAgentClient,
  createPluginSessionClient,
  createSteerClient,
} from "@/features/plugins/agent-client";
import {
  useStreamRuntime,
  useLangChainInterrupts,
  useLangChainState,
  useLangChainStream,
} from "@assistant-ui/react-langchain";
import {
  AttachmentInputContext,
  createChatAttachmentAdapter,
} from "@/features/attachments/hooks/use-chat-attachment-adapter";
import { AttachmentsClient } from "@/features/attachments/public/attachments-client";
import { AttachmentControlClient } from "@/features/attachments/control/attachments-client";
import {
  ApprovalPresentation,
  DelegatedApprovals,
  getOwnedApprovalToolCallIds,
  type ApprovalTaskRuntime,
} from "@/features/chat/components/approval-presentation";
import {
  ChatTranscript,
  RootAssistantMessage,
  RootUserMessage,
  RunActivityHost,
  useRunActivityDisclosure,
} from "@/features/chat/components/run-activity-presentation";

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
} from "@/components/assistant-ui/elements/thread.aui";
import { toast } from "@/components/ui/toast";
import { CreateWorkspaceDialog } from "@/features/workspaces/components/create-workspace-dialog";
import {
  AgentServerRuntimeContext,
  useAgentServerRuntime,
} from "@/lib/backend/lifecycle/agent-runtime";
import {
  WorkspaceRuntimeContext,
  WorkspaceExecutionRuntimeContext,
  useWorkspaceRuntime,
  useWorkspaceExecutionRuntime,
  type WorkspaceRuntimeContextValue,
  type WorkspaceExecutionRuntimeContextValue,
} from "@/features/workspaces/runtime";
import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import { PermissionProfileSelector } from "@/features/permissions/components/permission-profile-selector";
import { PermissionSettings } from "@/features/permissions/components/permission-settings";
import { createConversationPermissionSelections } from "@/features/permissions/permission-profile-client";
import { ComposerLayoutContext } from "@/components/assistant-ui/elements/composer";
import {
  WorkspacePreflightBar,
  type WorkspacePreflightBarProps,
} from "@/features/workspaces/components/workspace-preflight-bar";
import { useAgentServerLifecycle } from "@/lib/backend/lifecycle/use-agent-server-lifecycle";
import {
  useApplicationPermissionProfile,
  type ApplicationPermissionProfileController,
} from "@/features/permissions/hooks/use-application-permission-profile";
import { useWorkspaceCatalog } from "@/features/workspaces/hooks/use-workspace-catalog";
import { useWorkspaceExecutionReadiness } from "@/features/workspaces/hooks/use-workspace-execution-readiness";
import {
  WorkspaceSelectionProvider,
  useWorkspaceSelection,
} from "@/features/workspaces/hooks/use-workspace-selection";
import {
  createRemoteThreadListAdapter,
  hasThreadTitle,
  type ThreadListRequestStatus,
} from "@/features/chat/threads/thread-list-adapter";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import type { paths as AgentAttachmentPaths } from "@/features/attachments/control/attachments-contract.generated";
import {
  WorkspacesClient,
  WorkspacesClientError,
} from "@/features/workspaces/workspaces-client";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";
import {
  createWorkspaceSelectionStore,
  selectionFromWorkspace,
  type WorkspaceSelectionStore,
} from "@/features/workspaces/workspace-selection-store";
import { evaluateWorkspaceSendGate } from "@/features/workspaces/workspace-send-gate";
import {
  createWorkspaceRuntimeClient,
  type WorkspaceRuntimeClient,
} from "@/features/workspaces/workspace-runtime-client";
import { createBrowserWorkspaceFixturePicker } from "@/features/workspaces/browser-workspace-fixture";
import { parseRunActivityRecord } from "@/features/chat/run-activity-contract";
import type { ComposerSteerTarget } from "@/features/chat/hooks/use-composer-steer";

const EMPTY_RUN_UI: readonly unknown[] = [];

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
const DefaultPermissionProfileContext = createContext<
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
  const { compact } = useContext(ComposerLayoutContext);
  const { state, setProfile, retry } = useApplicationPermissionProfileRuntime();
  const defaults = useContext(DefaultPermissionProfileContext);
  const { selection } = useWorkspaceSelection();
  const [settingsOpen, setSettingsOpen] = useState(false);
  return (
    <>
      <PermissionProfileSelector
        state={state}
        iconOnly={compact}
        onSelect={setProfile}
        onRetry={retry}
        onOpenSettings={() => setSettingsOpen(true)}
      />
      {defaults && settingsOpen ? (
        <PermissionSettings
          open={settingsOpen}
          defaults={defaults}
          binding={selection}
          onOpenChange={(open) => {
            setSettingsOpen(open);
            if (!open) void retry();
          }}
        />
      ) : null}
    </>
  );
}

function ActivityFooter(props: PropsWithChildren) {
  const taskRuntime = useContext(ApprovalTaskRuntimeContext);
  const { state } = useAgentServerRuntime();
  return (
    <UserInputPresentation
      connection={state.phase === "ready" ? state.connection : undefined}
      refresh={taskRuntime?.refresh}
    >
      <DelegatedApprovals>
        <ApprovalPresentation taskRuntime={taskRuntime}>
          {props.children}
        </ApprovalPresentation>
      </DelegatedApprovals>
    </UserInputPresentation>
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
  const [webEnabled, setWebEnabled] = useState(false);
  const webAccess = useMemo<ComposerWebAccessState>(
    () => ({ enabled: webEnabled, setEnabled: setWebEnabled }),
    [webEnabled],
  );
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
          <AgentWebAccessContext.Provider value={webAccess}>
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
          </AgentWebAccessContext.Provider>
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
      {children}
    </AgentModelSelectionContext.Provider>
  );
}

const subscribeNoController = () => () => {};
const noControllerSnapshot = () => null;

function rememberThreadSelection(storageKey: string, remoteId: string | null) {
  try {
    if (remoteId === null) window.sessionStorage.removeItem(storageKey);
    else window.sessionStorage.setItem(storageKey, remoteId);
  } catch {
    // A restricted WebView can still navigate in the active runtime.
  }
}

function readThreadSelection(storageKey: string): string | null {
  try {
    const value = window.sessionStorage.getItem(storageKey);
    return value &&
      /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/iu.test(value)
      ? value
      : null;
  } catch {
    return null;
  }
}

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
  const selectionKey = `chat-thread-selection:${connection.agentServerUrl}:${connection.assistantId}`;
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
  const seenMain = useRef<{
    id: string;
    remoteId?: string;
    selectionKey: string;
  } | null>(null);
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
    const previous = seenMain.current;
    seenMain.current = { id: mainId, remoteId, selectionKey };
    if (previous?.id !== mainId) {
      if (
        !remoteId &&
        previous?.remoteId &&
        previous.selectionKey === selectionKey &&
        readThreadSelection(selectionKey) === previous.remoteId
      ) {
        // The official runtime can switch to a draft while deleting the active thread.
        rememberThreadSelection(selectionKey, null);
      }
      if (requested.current) {
        requested.current = null;
        load.bindTarget(mainId, active?.title || "新对话");
      } else load.begin(mainId, active?.title || "新对话", Boolean(remoteId));
    }
  }, [mainId, remoteId, active?.title, load, selectionKey]);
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
      rememberThreadSelection(selectionKey, null);
      const id = runtime.threads.getState().mainThreadId;
      requested.current = null;
      seenMain.current = { id, selectionKey };
      load.begin(id, "新对话", false);
    } catch {
      load.report(attempt, "history", "failed", "navigation");
    }
  }, [aui, connection, load, runtime, remoteId, selectionKey]);
  const restoredSelection = useRef<string | null>(null);
  useLayoutEffect(() => {
    if (restoredSelection.current === selectionKey) return;
    restoredSelection.current = selectionKey;
    if (remoteId || requested.current) return;
    const rememberedId = readThreadSelection(selectionKey);
    if (rememberedId) void selectThread(rememberedId);
  }, [remoteId, selectThread, selectionKey]);
  useEffect(() => {
    if (remoteId && state.targetId === mainId && state.phase === "ready") {
      rememberThreadSelection(selectionKey, remoteId);
    }
  }, [mainId, remoteId, selectionKey, state.phase, state.targetId]);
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
  const [permissionSelections] = useState(
    createConversationPermissionSelections,
  );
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
        initializePermissionSelection: permissionSelections.initialize,
      }),
    [
      connection.agentServerUrl,
      connection.assistantId,
      connection.uiAccessToken,
      onListStatusChange,
      permissionSelections,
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
  const [userInputDrafts] = useState<UserInputDrafts>(() => new Map());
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
            <ApplicationPermissionProfileRuntimeProvider
              selections={permissionSelections}
            >
              <WorkspaceExecutionRuntimeProvider connection={connection}>
                <MissingThreadTitleBackfill runtime={runtime} />
                <AgentModelSelectionProvider>
                  <AssistantThreadListStatusProvider
                    listStatus={listStatus}
                    runtime={runtime}
                  >
                    <UserInputDraftsContext.Provider value={userInputDrafts}>
                      {children}
                    </UserInputDraftsContext.Provider>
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
  selections,
}: PropsWithChildren<{
  selections: ReturnType<typeof createConversationPermissionSelections>;
}>) {
  const localId = useAuiState((state) => state.threads.mainThreadId);
  const remoteId = useAuiState(
    (state) =>
      state.threads.threadItems.find(
        (thread) => thread.id === state.threads.mainThreadId,
      )?.remoteId,
  );
  const client = useMemo(
    () =>
      remoteId
        ? selections.thread(remoteId)
        : localId
          ? selections.draft(localId)
          : selections.application,
    [localId, remoteId, selections],
  );
  const controller = useApplicationPermissionProfile({ client });
  const defaults = useApplicationPermissionProfile({
    client: selections.application,
  });
  return (
    <DefaultPermissionProfileContext.Provider value={defaults}>
      <ApplicationPermissionProfileContext.Provider value={controller}>
        {children}
      </ApplicationPermissionProfileContext.Provider>
    </DefaultPermissionProfileContext.Provider>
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
  const value = useMemo<WorkspaceExecutionRuntimeContextValue>(
    () => ({ state: executionReadiness, refresh: refreshExecutionReadiness }),
    [executionReadiness, refreshExecutionReadiness],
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

function useAgentRunCancel(
  connection: AgentServerConnection | undefined,
  threadId: string | undefined,
  stream: ReturnType<typeof useLangChainStream>,
): NonNullable<ComposerRunControls["cancellation"]> {
  const controller = stream?.[STREAM_CONTROLLER];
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
  const onCancel = useCallback<
    NonNullable<ComposerRunControls["cancellation"]>["onCancel"]
  >(
    (event) => {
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
    },
    [client, controller, stream, threadId],
  );
  const disabled = stopping || !client || !threadId;
  return useMemo(
    () => ({ pending: stopping, disabled, onCancel }),
    [disabled, onCancel, stopping],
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
  const { state: agentState, retry: retryAgent } = useAgentServerRuntime();
  const agentConnection =
    agentState.phase === "ready" ? agentState.connection : undefined;
  const activeRemoteThread = useAuiState(
    (state) =>
      state.threads.threadItems.find(
        (item) => item.id === state.threads.mainThreadId,
      )?.remoteId,
  );
  const stream = useLangChainStream();
  const running = useAuiState((state) => state.thread.isRunning);
  const ui = useLangChainState<readonly unknown[]>("ui", EMPTY_RUN_UI);
  const activeRootRun = useMemo(() => {
    if (
      !running ||
      !activeRemoteThread ||
      stream?.threadId !== activeRemoteThread
    )
      return undefined;
    for (const value of [...ui].reverse()) {
      if (!value || typeof value !== "object") continue;
      const item = value as { name?: unknown; props?: unknown };
      if (item.name !== "run_activity") continue;
      const run = parseRunActivityRecord(item.props);
      if (
        run?.recordKind === "run" &&
        run.threadId === activeRemoteThread &&
        !run.taskToolCallId
      )
        return run.terminal ? undefined : run;
    }
  }, [activeRemoteThread, running, stream?.threadId, ui]);
  const { control: rootPause, onSupplementAccepted } = useRootPause(
    agentConnection,
    activeRemoteThread,
    activeRootRun?.canPause ? activeRootRun.logicalRunId : undefined,
    activeRootRun?.canPause ? activeRootRun.transportRunId : undefined,
  );
  const composerCancellation = useAgentRunCancel(
    agentConnection,
    activeRemoteThread,
    stream,
  );
  const composerRunControls = useMemo<ComposerRunControls>(
    () => ({
      pause: rootPause,
      cancellation: activeRootRun
        ? composerCancellation
        : { ...composerCancellation, disabled: true },
    }),
    [activeRootRun, composerCancellation, rootPause],
  );
  const components = useMemo<ThreadComponents>(
    () => ({
      ...WORKSPACE_THREAD_COMPONENTS,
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
  const currentSteerTurn = activeRootRun?.canSteer
    ? activeRootRun.logicalRunId
    : undefined;
  const steerTarget = useMemo<ComposerSteerTarget | undefined>(() => {
    if (!agentConnection || !activeRemoteThread || !currentSteerTurn)
      return undefined;
    const send = createSteerClient(agentConnection);
    return {
      threadId: activeRemoteThread,
      logicalTurnId: currentSteerTurn,
      send: async (messageId, text, signal) => {
        await send(
          activeRemoteThread,
          {
            expectedLogicalTurnId: currentSteerTurn,
            messageId,
            text,
          },
          signal,
        );
        if (!signal.aborted) onSupplementAccepted();
      },
    };
  }, [
    agentConnection,
    activeRemoteThread,
    currentSteerTurn,
    onSupplementAccepted,
  ]);
  useEffect(() => {
    if (!agentConnection || !activeRemoteThread) return;
    const client = createPluginSessionClient(agentConnection);
    const subscriptionId = crypto.randomUUID();
    let disposed = false;
    const subscribe = () => {
      if (disposed) return;
      void client
        .subscribeMcp(activeRemoteThread, subscriptionId, true)
        .then(() => {
          if (disposed)
            return client.subscribeMcp(
              activeRemoteThread,
              subscriptionId,
              false,
            );
        })
        .catch(() => undefined);
    };
    subscribe();
    const interval = setInterval(subscribe, 15_000);
    return () => {
      disposed = true;
      clearInterval(interval);
      void client
        .subscribeMcp(activeRemoteThread, subscriptionId, false)
        .catch(() => undefined);
    };
  }, [agentConnection, activeRemoteThread]);
  const references = useComposerReferenceItems(agentConnection);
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
      onRetryCatalog: retryApiFromComposer,
      onRetryExecution: retryAgentFromComposer,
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
          <ComposerRunControlContext.Provider value={composerRunControls}>
            <ChatTranscript
              disclosure={disclosure}
              externallyOwnedToolCallIds={ownedToolCallIds}
              {...references}
              mcpConnection={agentConnection}
              mcpThreadId={activeRemoteThread}
              modelSelection={modelSelection}
              webAccess={webAccess}
              components={components}
              sendDisabledReason={
                sendGate.allowed ? undefined : sendGate.reason
              }
              steerTarget={steerTarget}
              steerDisabledReason={
                sendGate.allowed ? undefined : sendGate.reason
              }
            />
          </ComposerRunControlContext.Provider>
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
  const pluginItems = useMemo((): Unstable_Mention[] => {
    if (!connection || plugins.phase !== "ready") return [];
    return plugins.plugins
      .filter(
        (plugin) =>
          plugin.enabled && plugin.installationState !== "notInstalled",
      )
      .map((plugin) => ({
        id: plugin.packageId,
        type: "plugin",
        label: /[\]\r\n]/u.test(plugin.displayName)
          ? plugin.packageId
          : plugin.displayName,
        description:
          plugin.description ?? plugin.presentation.description ?? undefined,
        icon: plugin.packageId,
      }));
  }, [connection, plugins]);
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
    pluginItems,
    skillsLoading: skills.phase === "loading",
    pluginsLoading: plugins.phase === "loading",
    skillsError:
      skills.phase === "failed" || skills.agentPhase === "failed"
        ? "技能目录暂不可用，请重新打开重试"
        : undefined,
    pluginsError:
      plugins.phase === "failed"
        ? "部分插件目录暂不可用，请重新打开重试"
        : undefined,
    onRefreshReferences,
  };
}
