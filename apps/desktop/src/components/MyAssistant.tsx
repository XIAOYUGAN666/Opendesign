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
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import { AttachmentInputContext, createChatAttachmentAdapter } from "@/hooks/use-chat-attachment-adapter";
import { AttachmentsClient } from "@/lib/api-server/attachments-client";
import { AttachmentControlClient } from "@/lib/agent-server/attachments-client";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ApprovalPresentation } from "@/components/chat/approval-presentation";
import { ProjectToolCallPresentation } from "@/components/chat/tool-call-presentation";
import { AssistantMessage } from "@/components/assistant-ui/assistant-message";
import { KnowledgeCitationsDataUI } from "@/components/chat/knowledge-citation-text";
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

import {
  Thread,
  type ThreadComponents,
  type ThreadProps,
} from "@/components/assistant-ui/elements/thread.aui";
import { CreateProjectDialog } from "@/components/chat/create-project-dialog";
import { useApiServerRuntime } from "@/components/api-server-provider";
import { PermissionProfileSelector } from "@/components/chat/permission-profile-selector";
import {
  ProjectPreflightBar,
  type ProjectPreflightBarProps,
} from "@/components/chat/project-preflight-bar";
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
  useProjectCatalog,
  type UseProjectCatalogResult,
} from "@/hooks/use-project-catalog";
import {
  useProjectExecutionReadiness,
  type ProjectExecutionReadinessState,
} from "@/hooks/use-project-execution-readiness";
import {
  ProjectSelectionProvider,
  useProjectSelection,
} from "@/hooks/use-project-selection";
import {
  createRemoteThreadListAdapter,
  hasThreadTitle,
  type ThreadListRequestStatus,
} from "@/lib/agent-server/thread-list-adapter";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import {
  ProjectsClient,
  ProjectsClientError,
} from "@/lib/api-server/projects-client";
import type { ProjectSummary } from "@/lib/api-server/project-contract";
import {
  createProjectSelectionStore,
  selectionFromProject,
  type ProjectSelectionStore,
} from "@/lib/projects/project-selection-store";
import { evaluateProjectSendGate } from "@/lib/projects/project-send-gate";
import {
  createProjectRuntimeClient,
  type ProjectRuntimeClient,
} from "@/lib/agent-server/project-runtime-client";
import { createBrowserWorkspaceFixturePicker } from "@/lib/desktop/browser-workspace-fixture";

type AgentServerRuntimeContextValue = UseAgentServerLifecycleResult;

type ProjectRuntimeContextValue = {
  readonly api: UseApiServerLifecycleResult;
  readonly catalog: UseProjectCatalogResult;
  readonly client: ProjectsClient | null;
  readonly selectionStore: ProjectSelectionStore;
};

type ProjectExecutionRuntimeContextValue = {
  readonly state: ProjectExecutionReadinessState;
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
const ProjectRuntimeContext = createContext<
  ProjectRuntimeContextValue | undefined
>(undefined);
const ProjectExecutionRuntimeContext = createContext<
  ProjectExecutionRuntimeContextValue | undefined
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
const ProjectComposerFooterContext = createContext<
  ProjectPreflightBarProps | undefined
>(undefined);

function ProjectComposerFooter() {
  const props = useContext(ProjectComposerFooterContext);
  return props ? <ProjectPreflightBar {...props} /> : null;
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

const PROJECT_THREAD_COMPONENTS: ThreadComponents = {
  AssistantMessage,
  ToolFallback: ProjectToolCallPresentation,
  ViewportFooterInteraction: ApprovalPresentation,
  ComposerActionBarLeading: PermissionProfileComposerAction,
  ComposerFooter: ProjectComposerFooter,
};

export function MyAssistantProvider({ children }: PropsWithChildren) {
  const lifecycle = useAgentServerLifecycle();
  const api = useApiServerRuntime();
  const [selectionStore] = useState(createProjectSelectionStore);
  const client = useMemo(() => {
    if (api.state.phase !== "ready") return null;
    try {
      return new ProjectsClient({
        apiServerUrl: api.state.connection.apiServerUrl,
        publicAccessToken: api.state.connection.publicAccessToken,
      });
    } catch {
      return null;
    }
  }, [api.state]);
  const catalog = useProjectCatalog({
    client,
    enabled: api.state.phase === "ready",
  });
  const selectableProjectIds = useMemo(
    () =>
      new Set(
        // Keep unavailable projects selectable for the explicit relink
        // recovery action. The send gate still rejects them until the API
        // reports an active workspace binding.
        catalog.activeProjects.map((project) => project.id),
      ),
    [catalog.activeProjects],
  );
  const projectRuntime = useMemo<ProjectRuntimeContextValue>(
    () => ({ api, catalog, client, selectionStore }),
    [api, catalog, client, selectionStore],
  );

  return (
    <AgentServerRuntimeContext.Provider value={lifecycle}>
      <ProjectRuntimeContext.Provider value={projectRuntime}>
        <ProjectSelectionProvider
          store={selectionStore}
          selectableProjectIds={selectableProjectIds}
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
        </ProjectSelectionProvider>
      </ProjectRuntimeContext.Provider>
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
  readonly selectionStore: ProjectSelectionStore;
}>) {
  const apiRuntime = useApiServerRuntime();
  const apiConnection = apiRuntime.state.phase === "ready" ? apiRuntime.state.connection : undefined;
  const attachmentController = useMemo(() => apiConnection ? createChatAttachmentAdapter({
    api: new AttachmentsClient(apiConnection), control: new AttachmentControlClient(connection),
  }) : undefined, [apiConnection, connection]);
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
    const unsubscribe = runtime.threads.subscribe(() => attachmentController?.abortPending());
    return () => { unsubscribe(); attachmentController?.dispose(); };
  }, [runtime, attachmentController]);

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <AttachmentInputContext.Provider value={attachmentController}>
      <KnowledgeCitationsDataUI />
      <ApplicationPermissionProfileRuntimeProvider>
        <ProjectExecutionRuntimeProvider connection={connection}>
          <MissingThreadTitleBackfill runtime={runtime} />
          <AgentModelSelectionProvider>
            <AssistantThreadListStatusProvider
              listStatus={listStatus}
              runtime={runtime}
            >
              {children}
            </AssistantThreadListStatusProvider>
          </AgentModelSelectionProvider>
        </ProjectExecutionRuntimeProvider>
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

function ProjectExecutionRuntimeProvider({
  connection,
  children,
}: PropsWithChildren<{
  readonly connection: AgentServerConnection;
}>) {
  const { selection } = useProjectSelection();
  const activeThreadId = useAuiState((state) => {
    const active = state.threads.threadItems.find(
      (thread) => thread.id === state.threads.mainThreadId,
    );
    return active?.remoteId ?? null;
  });
  const projectRuntimeClient = useMemo<ProjectRuntimeClient>(
    () => createProjectRuntimeClient({ connection }),
    [connection],
  );
  const { state: executionReadiness, refresh: refreshExecutionReadiness } =
    useProjectExecutionReadiness({
      connection,
      projectId: selection?.projectId ?? null,
      workspaceBindingVersion: selection?.workspaceBindingVersion ?? null,
      threadId: activeThreadId,
      client: projectRuntimeClient,
    });
  const requireChangeSetAction = useCallback(() => {
    const readiness = executionReadiness.readiness;
    if (!selection || !readiness?.changeSetId) return null;
    return {
      client: projectRuntimeClient,
      projectId: selection.projectId,
      changeSetId: readiness.changeSetId,
    };
  }, [executionReadiness.readiness, projectRuntimeClient, selection]);
  const exportChangeSet = useCallback(async () => {
    const action = requireChangeSetAction();
    if (!action) return;
    const { blob, filename } = await action.client.exportChangeSet(
      action.projectId,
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
    await action.client.abandonChangeSet(action.projectId, action.changeSetId);
    refreshExecutionReadiness();
  }, [refreshExecutionReadiness, requireChangeSetAction]);
  const recoverChangeSet = useCallback(async () => {
    const action = requireChangeSetAction();
    if (!action) return;
    await action.client.recoverChangeSet(action.projectId, action.changeSetId);
    refreshExecutionReadiness();
  }, [refreshExecutionReadiness, requireChangeSetAction]);
  const value = useMemo<ProjectExecutionRuntimeContextValue>(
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
    <ProjectExecutionRuntimeContext.Provider value={value}>
      {children}
    </ProjectExecutionRuntimeContext.Provider>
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

export function MyAssistant() {
  const aui = useAui();
  const modelSelection = useAgentModelSelection();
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
  const { api, catalog, client } = useProjectRuntime();
  const { state: apiState, retry: retryApi } = api;
  const { state: agentState, retry: retryAgent } = useAgentServerRuntime();
  const references = useComposerReferenceItems(
    agentState.phase === "ready" ? agentState.connection : undefined,
  );
  const { selection, selectProject, reset } = useProjectSelection();
  const browserWorkspacePicker = useMemo(
    () =>
      process.env.NODE_ENV === "development" &&
      process.env.NEXT_PUBLIC_BROWSER_DEV === "1"
        ? createBrowserWorkspaceFixturePicker()
        : undefined,
    [],
  );
  const activeProject = selection
    ? (catalog.byId.get(selection.projectId) ?? null)
    : null;
  const projectExecutionRuntime = useProjectExecutionRuntime();
  const permissionProfile = useApplicationPermissionProfileRuntime();
  const sendGate = evaluateProjectSendGate({
    apiState,
    agentState,
    selection,
    project: activeProject,
    execution:
      projectExecutionRuntime.state.phase === "ready"
        ? projectExecutionRuntime.state.readiness
        : null,
    permissionProfile: permissionProfile.state,
  });
  const [dialogOpen, setDialogOpen] = useState(false);
  const [projectToRelink, setProjectToRelink] = useState<ProjectSummary | null>(
    null,
  );

  const openCreateProject = useCallback(() => {
    setProjectToRelink(null);
    setDialogOpen(true);
  }, []);
  const openRelinkProject = useCallback(() => {
    if (!activeProject) return;
    setProjectToRelink(activeProject);
    setDialogOpen(true);
  }, [activeProject]);
  const requireClient = useCallback(() => {
    if (!client) throw new ProjectsClientError("apiUnavailable");
    return client;
  }, [client]);
  const createManaged = useCallback(
    async (request: { name: string }) => {
      const created = await requireClient().createManagedProject(request);
      await catalog.reload();
      return created;
    },
    [catalog, requireClient],
  );
  const createLinked = useCallback(
    async (request: { folderIntentId: string }) => {
      const created = await requireClient().createLinkedProject(request);
      await catalog.reload();
      return created;
    },
    [catalog, requireClient],
  );
  const relinkProject = useCallback(
    async (request: { projectId: string; folderIntentId: string }) => {
      const updated = await requireClient().relinkProject(
        request.projectId,
        request.folderIntentId,
      );
      await catalog.reload();
      return updated;
    },
    [catalog, requireClient],
  );
  const afterCreate = useCallback(
    (project: Parameters<typeof selectionFromProject>[0]) => {
      selectProject(selectionFromProject(project));
    },
    [selectProject],
  );
  const reloadProjectForReselection = useCallback(() => {
    reset();
    void catalog.reload().catch(() => undefined);
  }, [catalog, reset]);
  const selectComposerProject = useCallback(
    (project: ProjectSummary) => selectProject(selectionFromProject(project)),
    [selectProject],
  );
  const retryApiFromComposer = useCallback(() => {
    void retryApi().catch(() => undefined);
  }, [retryApi]);
  const retryAgentFromComposer = useCallback(() => {
    void retryAgent().catch(() => undefined);
  }, [retryAgent]);
  const projectComposerFooter = useMemo<ProjectPreflightBarProps>(
    () => ({
      projects: catalog.activeProjects,
      selection,
      gate: sendGate,
      onSelect: selectComposerProject,
      onCreateProject: openCreateProject,
      onRetryApi: retryApiFromComposer,
      onRetryAgent: retryAgentFromComposer,
      onRelink: openRelinkProject,
      onReloadProject: reloadProjectForReselection,
    }),
    [
      catalog.activeProjects,
      openCreateProject,
      openRelinkProject,
      reloadProjectForReselection,
      retryAgentFromComposer,
      retryApiFromComposer,
      selectComposerProject,
      sendGate,
      selection,
    ],
  );

  return (
    <>
      <ProjectComposerFooterContext.Provider value={projectComposerFooter}>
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
            components={PROJECT_THREAD_COMPONENTS}
            sendDisabledReason={sendGate.allowed ? undefined : sendGate.reason}
          />
        )}
      </ProjectComposerFooterContext.Provider>
      <CreateProjectDialog
        open={dialogOpen}
        onOpenChange={(nextOpen) => {
          setDialogOpen(nextOpen);
          if (!nextOpen) setProjectToRelink(null);
        }}
        onCreateManaged={createManaged}
        onCreateLinked={createLinked}
        onRelink={relinkProject}
        projectToRelink={projectToRelink}
        onCreated={afterCreate}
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

export function useProjectRuntime(): ProjectRuntimeContextValue {
  const context = useContext(ProjectRuntimeContext);
  if (!context) {
    throw new Error(
      "useProjectRuntime must be used within MyAssistantProvider.",
    );
  }
  return context;
}

export function useOptionalProjectExecutionRuntime():
  ProjectExecutionRuntimeContextValue | undefined {
  return useContext(ProjectExecutionRuntimeContext);
}

export function useProjectExecutionRuntime(): ProjectExecutionRuntimeContextValue {
  const context = useContext(ProjectExecutionRuntimeContext);
  if (!context) {
    throw new Error(
      "useProjectExecutionRuntime must be used within MyAssistantProvider.",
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
