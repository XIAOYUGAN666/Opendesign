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
import { CreateProjectDialog } from "@/components/chat/create-project-dialog";
import { ProjectPreflightBar } from "@/components/chat/project-preflight-bar";
import {
  useApiServerLifecycle,
  type UseApiServerLifecycleResult,
} from "@/hooks/use-api-server-lifecycle";
import {
  useAgentServerLifecycle,
  type UseAgentServerLifecycleResult,
} from "@/hooks/use-agent-server-lifecycle";
import {
  useProjectCatalog,
  type UseProjectCatalogResult,
} from "@/hooks/use-project-catalog";
import { useProjectMigrationStatus } from "@/hooks/use-project-migration-status";
import {
  ProjectSelectionProvider,
  useProjectSelection,
} from "@/hooks/use-project-selection";
import {
  createRemoteThreadListAdapter,
  hasThreadTitle,
  type ThreadListRequestStatus,
} from "@/lib/agent-server/thread-list-adapter";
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
import { isBrowserProjectExecutionFixtureEnabled } from "@/lib/projects/project-execution-readiness";
import { createBrowserWorkspaceFixturePicker } from "@/lib/desktop/browser-workspace-fixture";

type AgentServerRuntimeContextValue = UseAgentServerLifecycleResult;

type ProjectRuntimeContextValue = {
  readonly api: UseApiServerLifecycleResult;
  readonly catalog: UseProjectCatalogResult;
  readonly client: ProjectsClient | null;
  readonly selectionStore: ProjectSelectionStore;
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

const AgentServerThreadListContext = createContext<
  AgentServerThreadListStatus | undefined
>(undefined);
const AgentModelSelectionContext = createContext<
  AgentModelSelectionState | undefined
>(undefined);

export function MyAssistantProvider({ children }: PropsWithChildren) {
  const lifecycle = useAgentServerLifecycle();
  const api = useApiServerLifecycle();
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
        catalog.activeProjects
          .filter(
            (project) =>
              project.status === "active" &&
              project.primaryWorkspace.status === "active",
          )
          .map((project) => project.id),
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
  connection: {
    readonly agentServerUrl: string;
    readonly assistantId: string;
    readonly uiAccessToken: string;
  };
  readonly selectionStore: ProjectSelectionStore;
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
  const runtime = useStreamRuntime({
    apiUrl: connection.agentServerUrl,
    assistantId: connection.assistantId,
    defaultHeaders: {
      Authorization: `Bearer ${connection.uiAccessToken}`,
    },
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
  const { api, catalog, client } = useProjectRuntime();
  const { state: agentState, retry: retryAgent } = useAgentServerRuntime();
  const { selection, selectProject, reset } = useProjectSelection();
  const activeThread = useAuiState((state) => state.threadListItem);
  const projectExecutionFixtureEnabled =
    isBrowserProjectExecutionFixtureEnabled();
  const browserWorkspacePicker = useMemo(
    () =>
      projectExecutionFixtureEnabled
        ? createBrowserWorkspaceFixturePicker()
        : undefined,
    [projectExecutionFixtureEnabled],
  );
  const activeProject = selection
    ? (catalog.byId.get(selection.projectId) ?? null)
    : null;
  const migrationStatus = useProjectMigrationStatus(
    agentState.phase === "ready" ? agentState.connection : null,
  );
  const migrationState =
    activeThread?.custom?.migrationState === "pending" ||
    migrationStatus.status === "running"
      ? "pending"
      : migrationStatus.status === "failed"
        ? "failed"
        : "idle";
  const sendGate = evaluateProjectSendGate({
    apiState: api.state,
    agentState,
    migrationState,
    selection,
    project: activeProject,
    executionReady: projectExecutionFixtureEnabled,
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
    async (request: { name: string; folderIntentId: string }) => {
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
  const EmptyStateAfterComposer = useCallback(
    function EmptyStateAfterComposer() {
      return (
        <ProjectPreflightBar
          projects={catalog.activeProjects}
          selection={selection}
          gate={sendGate}
          onSelect={(project) => selectProject(selectionFromProject(project))}
          onCreateProject={openCreateProject}
          onRetryApi={() => void api.retry().catch(() => undefined)}
          onRetryAgent={() => void retryAgent().catch(() => undefined)}
          onRelink={openRelinkProject}
          onReloadProject={reloadProjectForReselection}
        />
      );
    },
    [
      api,
      catalog,
      openCreateProject,
      openRelinkProject,
      reloadProjectForReselection,
      retryAgent,
      selectProject,
      sendGate,
      selection,
    ],
  );

  return (
    <>
      <Thread
        modelSelection={useAgentModelSelection()}
        components={{ EmptyStateAfterComposer }}
        sendDisabledReason={sendGate.allowed ? undefined : sendGate.reason}
      />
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

export function useThreadListStatus(): AgentServerThreadListStatus {
  const context = useContext(AgentServerThreadListContext);
  if (!context) {
    throw new Error(
      "useThreadListStatus must be used within MyAssistantProvider.",
    );
  }

  return context;
}
