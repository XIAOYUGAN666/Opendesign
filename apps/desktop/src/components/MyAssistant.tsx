"use client";

import {
  AssistantRuntimeProvider,
  useAui,
  useAuiState,
  type Unstable_Mention,
} from "@assistant-ui/react";
import { useSkillCatalog } from "@/hooks/use-skill-catalog";
import { usePluginRuntime } from "@/components/plugins/plugins/plugin-runtime-provider";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import {
  useStreamRuntime,
  useLangChainStream,
  useLangChainInterrupts,
} from "@assistant-ui/react-langchain";
import {
  AttachmentInputContext,
  createChatAttachmentAdapter,
} from "@/hooks/use-chat-attachment-adapter";
import { AttachmentsClient } from "@/lib/api-server/attachments-client";
import { AttachmentControlClient } from "@/lib/agent-server/attachments-client";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  ApprovalPresentation,
  getOwnedApprovalToolCallIds,
} from "@/components/chat/approval-presentation";
import {
  RootAssistantMessage,
  RunActivityHost,
  useRunActivityDisclosure,
} from "@/components/chat/run-activity-presentation";
import {
  SourceTextPart,
  SourceDataUI,
} from "@/components/chat/source-presentation";
import {
  TaskGroupPresentation,
  taskPresentationGroupBy,
} from "@/components/chat/task-presentation";
import { GRAPH_SCHEMA_VERSION } from "@/lib/agent-server/generated/presentation-contract";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
  type ComponentProps,
} from "react";

import {
  Thread,
  type ThreadComponents,
  type ThreadProps,
} from "@/components/assistant-ui/elements/thread.aui";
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

export type AgentServerThreadListStatus = {
  readonly status: ThreadListRequestStatus;
  readonly isLoading: boolean;
  readonly isLoadingMore: boolean;
  readonly hasMore: boolean;
  readonly reload: () => Promise<void>;
  readonly loadMore: () => Promise<void>;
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
const ApplicationPermissionProfileContext = createContext<
  ApplicationPermissionProfileController | undefined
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

function LegacySourceText(props: ComponentProps<typeof SourceTextPart>) {
  return <SourceTextPart {...props} historyReadOnly />;
}
function ActivityFooter({
  historyReadOnly,
  ...props
}: ComponentProps<typeof RunActivityHost> & { historyReadOnly?: boolean }) {
  return (
    <RunActivityHost {...props}>
      <ApprovalPresentation historyReadOnly={historyReadOnly}>
        {props.children}
      </ApprovalPresentation>
    </RunActivityHost>
  );
}
const WORKSPACE_THREAD_COMPONENTS: ThreadComponents = {
  AssistantMessage: RootAssistantMessage,
  Text: SourceTextPart,
  TaskGroup: TaskGroupPresentation,
  groupBy: taskPresentationGroupBy,
  ViewportFooterInteraction: ActivityFooter,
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
  selectionStore,
  children,
}: PropsWithChildren<{
  connection: AgentServerConnection;
  readonly selectionStore: WorkspaceSelectionStore;
}>) {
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
  const runtime = useStreamRuntime({
    apiUrl: connection.agentServerUrl,
    assistantId: connection.assistantId,
    defaultHeaders,
    unstable_threadListAdapter: threadListAdapter,
    adapters: { attachments: attachmentController?.adapter },
  });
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
    <AssistantRuntimeProvider runtime={runtime}>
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

type ExecutionCompatibility =
  "new" | "loading" | "compatible" | "readonly" | "error";
export function useThreadExecutionCompatibility(): ExecutionCompatibility {
  const stream = useLangChainStream();
  const active = useAuiState((state) =>
    state.threads.threadItems.find(
      (item) => item.id === state.threads.mainThreadId,
    ),
  );
  const remoteId = active?.remoteId;
  const [result, setResult] = useState<{
    id: string;
    status: ExecutionCompatibility;
  } | null>(null);
  const client = stream?.client;
  useEffect(() => {
    if (!remoteId || !client) return;
    let current = true;
    void client.threads.get(remoteId).then(
      (thread) => {
        if (current)
          setResult({
            id: remoteId,
            status:
              thread.metadata?.graph_schema_version === GRAPH_SCHEMA_VERSION
                ? "compatible"
                : "readonly",
          });
      },
      () => {
        if (current) setResult({ id: remoteId, status: "error" });
      },
    );
    return () => {
      current = false;
    };
  }, [remoteId, client]);
  if (!remoteId) return active?.status === "new" ? "new" : "loading";
  if (!client) return "error";
  return result?.id === remoteId ? result.status : "loading";
}

export function MyAssistant() {
  const aui = useAui();
  const modelSelection = useAgentModelSelection();
  const compatibility = useThreadExecutionCompatibility();
  const historyReadOnly =
    compatibility !== "new" && compatibility !== "compatible";
  const disclosure = useRunActivityDisclosure();
  const rawInterrupts = useLangChainInterrupts();
  const messages = useAuiState((state) => state.thread.messages);
  const ownedToolCallIds = useMemo(
    () => getOwnedApprovalToolCallIds(rawInterrupts, messages),
    [rawInterrupts, messages],
  );
  const contentComponents = useMemo(
    () => ({
      Text: compatibility === "readonly" ? LegacySourceText : SourceTextPart,
    }),
    [compatibility],
  );
  const components: ThreadComponents = {
    ...WORKSPACE_THREAD_COMPONENTS,
    AssistantMessageProps: {
      disclosure,
      historyReadOnly,
      contentComponents,
      externallyOwnedToolCallIds: ownedToolCallIds,
    } satisfies ComponentProps<typeof RootAssistantMessage>,
    ViewportFooterInteractionProps: {
      disclosure,
      historyReadOnly,
    } satisfies Omit<ComponentProps<typeof ActivityFooter>, "children">,
  };
  const [reloadingHistory, setReloadingHistory] = useState(false);
  const historyUnavailable = useAuiState((state) => {
    const active = state.threads.threadItems.find(
      (thread) => thread.id === state.threads.mainThreadId,
    );
    return (
      active?.status === "regular" &&
      Boolean(active.remoteId) &&
      hasThreadTitle(active.title) &&
      !state.thread.isLoading &&
      state.thread.isEmpty
    );
  });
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
      <SourceDataUI historyReadOnly={compatibility === "readonly"} />
      <WorkspaceComposerFooterContext.Provider value={workspaceComposerFooter}>
        {historyUnavailable ? (
          <div className="grid h-full place-items-center p-6">
            <Alert className="max-w-md" variant="destructive">
              <AlertTitle>对话消息无法读取</AlertTitle>
              <AlertDescription>
                对话记录仍在，但消息没有加载成功。请重新加载；如果仍为空，请保留本地数据。
              </AlertDescription>
              <Button
                className="mt-3"
                disabled={reloadingHistory}
                onClick={() => {
                  setReloadingHistory(true);
                  void aui.threads
                    .reloadMainThread()
                    .catch(() => undefined)
                    .finally(() => setReloadingHistory(false));
                }}
                type="button"
                variant="outline"
              >
                {reloadingHistory ? "重新加载中…" : "重新加载"}
              </Button>
            </Alert>
          </div>
        ) : (
          <Thread
            {...references}
            modelSelection={modelSelection}
            components={components}
            historyReadOnly={historyReadOnly}
            sendDisabledReason={sendGate.allowed ? undefined : sendGate.reason}
          />
        )}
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
  const skills = useSkillCatalog(connection);
  const { state: plugins, refresh: refreshPlugins } = usePluginRuntime();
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
          if (plugin.detail.attachmentState !== "attached") return;
          const catalog = await client.getTools(plugin);
          if (
            !catalog?.tools.some(
              (tool) => tool.enabled && tool.approval !== "block",
            )
          )
            return;
          return {
            id: plugin.packageId,
            type: "plugin",
            label: /[\]\r\n]/u.test(plugin.displayName)
              ? plugin.packageId
              : plugin.displayName,
            description: plugin.presentation.summary,
            icon: plugin.presentation.iconKey,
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
            .filter(
              (entry) =>
                entry.installState === "installed" &&
                entry.synced &&
                entry.enabled,
            )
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
