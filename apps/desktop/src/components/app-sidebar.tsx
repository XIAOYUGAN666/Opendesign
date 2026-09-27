"use client";

import { ThreadListPrimitive } from "@assistant-ui/react";
import { BookOpen, Puzzle, RefreshCw, SquarePen } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  useSyncExternalStore,
} from "react";

import {
  useAgentServerRuntime,
  useProjectRuntime,
  useThreadListStatus,
} from "@/components/MyAssistant";
import { useProjectSelection } from "@/hooks/use-project-selection";
import type { AgentServerLifecycleState } from "@/hooks/use-agent-server-lifecycle";
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
  SidebarTrigger,
} from "@/components/ui/sidebar";
import { useAuiState } from "@assistant-ui/react";
import { ProjectThreadTree } from "@/components/chat/project-thread-tree";
import {
  PROJECT_THREAD_EXPAND_STEP,
  PROJECT_THREAD_INITIAL_LIMIT,
  projectThreadProjection,
  type ProjectThreadGroup,
} from "@/lib/projects/project-thread-projection";
import { selectionFromProject } from "@/lib/projects/project-selection-store";
import {
  createThreadTitle,
  hasThreadTitle,
} from "@/lib/agent-server/thread-title";
const PROJECT_EXPANSION_STORAGE_KEY = "sidebar.project-expansion.v1";
const subscribeToHydration = () => () => undefined;
const getClientHydrationSnapshot = () => true;
const getServerHydrationSnapshot = () => false;

function readProjectIds(storageKey: string): string[] {
  if (typeof window === "undefined") return [];
  try {
    const parsed: unknown = JSON.parse(
      window.localStorage.getItem(storageKey) ?? "[]",
    );
    return Array.isArray(parsed)
      ? parsed.filter(
          (projectId): projectId is string =>
            typeof projectId === "string" && projectId.length > 0,
        )
      : [];
  } catch {
    return [];
  }
}

function writeProjectIds(storageKey: string, projectIds: readonly string[]) {
  try {
    window.localStorage.setItem(storageKey, JSON.stringify(projectIds));
  } catch {
    // Sidebar preferences are optional and never gate history.
  }
}

function useProjectExpansion() {
  const [expandedProjectIds, setExpandedProjectIds] = useState(() =>
    readProjectIds(PROJECT_EXPANSION_STORAGE_KEY),
  );
  const [projectLimits, setProjectLimits] = useState<Record<string, number>>(
    {},
  );

  const expandedSet = useMemo(
    () => new Set(expandedProjectIds),
    [expandedProjectIds],
  );
  const visibleLimitsMap = useMemo(
    () => new Map(Object.entries(projectLimits)),
    [projectLimits],
  );

  const open = useCallback((projectId: string) => {
    setExpandedProjectIds((current) => {
      if (current.includes(projectId)) return current;
      const next = [...current, projectId];
      writeProjectIds(PROJECT_EXPANSION_STORAGE_KEY, next);
      return next;
    });
  }, []);

  const toggle = useCallback((projectId: string) => {
    setExpandedProjectIds((current) => {
      const wasOpen = current.includes(projectId);
      const next = wasOpen
        ? current.filter((id) => id !== projectId)
        : [...current, projectId];
      writeProjectIds(PROJECT_EXPANSION_STORAGE_KEY, next);
      if (wasOpen) {
        // 折叠即重置：收起项目时，重置回初始 20 个
        setProjectLimits((currentLimits) => {
          if (!(projectId in currentLimits)) return currentLimits;
          const nextLimits = { ...currentLimits };
          delete nextLimits[projectId];
          return nextLimits;
        });
      }
      return next;
    });
  }, []);

  const expandMore = useCallback(
    (projectId: string) => {
      open(projectId);
      setProjectLimits((current) => {
        const currentLimit = current[projectId] ?? PROJECT_THREAD_INITIAL_LIMIT;
        return {
          ...current,
          [projectId]: currentLimit + PROJECT_THREAD_EXPAND_STEP,
        };
      });
    },
    [open],
  );

  return {
    expandedSet,
    visibleLimitsMap,
    projectLimits,
    open,
    toggle,
    expandMore,
  };
}

export function AppSidebar() {
  const { state } = useAgentServerRuntime();
  const isReady = state.phase === "ready";

  return (
    <Sidebar
      aria-label="主导航"
      collapsible="icon"
      data-testid="app-sidebar"
      role="navigation"
      style={{ bottom: 0, height: "auto", top: "2.5rem" }}
    >
      <SidebarHeader className="h-12 justify-center">
        <SidebarTrigger className="ml-auto" />
      </SidebarHeader>
      <SidebarContent>
        <NewConversationGroup ready={isReady} />
        <ProjectHistoryGroup phase={state.phase} />
      </SidebarContent>
    </Sidebar>
  );
}

function NewConversationGroup({ ready }: { ready: boolean }) {
  const pathname = usePathname();
  return (
    <SidebarGroup>
      <SidebarMenu>
        <SidebarMenuItem>
          {ready ? (
            <ReadyNewConversationButton />
          ) : (
            <SidebarMenuButton
              disabled
              render={<button disabled type="button" />}
              tooltip="新对话"
            >
              <SquarePen aria-hidden="true" />
              <span>新对话</span>
            </SidebarMenuButton>
          )}
        </SidebarMenuItem>
        <SidebarMenuItem>
          <SidebarMenuButton
            isActive={pathname === "/knowledge"}
            render={<Link href="/knowledge" />}
            tooltip="知识库"
          >
            <BookOpen aria-hidden="true" />
            <span>知识库</span>
          </SidebarMenuButton>
        </SidebarMenuItem>
        <SidebarMenuItem>
          <SidebarMenuButton
            isActive={pathname === "/plugins" || pathname === "/plugins/skills"}
            render={<Link href="/plugins" />}
            tooltip="插件"
          >
            <Puzzle aria-hidden="true" />
            <span>插件</span>
          </SidebarMenuButton>
        </SidebarMenuItem>
      </SidebarMenu>
    </SidebarGroup>
  );
}

function ReadyNewConversationButton() {
  const { reset } = useProjectSelection();
  const pathname = usePathname();
  const router = useRouter();
  return (
    <SidebarMenuButton
      render={<ThreadListPrimitive.New />}
      onClickCapture={() => {
        reset();
        if (pathname !== "/") router.push("/");
      }}
      tooltip="新对话"
    >
      <SquarePen aria-hidden="true" />
      <span>新对话</span>
    </SidebarMenuButton>
  );
}

function ProjectHistoryGroup({
  phase,
}: {
  phase: AgentServerLifecycleState["phase"];
}) {
  return (
    <SidebarGroup>
      <SidebarGroupLabel>项目</SidebarGroupLabel>
      <SidebarGroupContent className="group-data-[collapsible=icon]:hidden">
        {phase === "ready" ? (
          <ReadyHistory />
        ) : phase === "failed" ? (
          <UnavailableHistory />
        ) : (
          <LoadingHistory />
        )}
      </SidebarGroupContent>
    </SidebarGroup>
  );
}

function LoadingHistory() {
  const isHydrated = useSyncExternalStore(
    subscribeToHydration,
    getClientHydrationSnapshot,
    getServerHydrationSnapshot,
  );

  return (
    <SidebarMenu aria-label="项目加载中">
      {isHydrated
        ? Array.from({ length: 3 }, (_, index) => (
            <SidebarMenuItem key={index}>
              <SidebarMenuSkeleton showIcon />
            </SidebarMenuItem>
          ))
        : null}
    </SidebarMenu>
  );
}

function UnavailableHistory() {
  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <span className="block px-2 py-1 text-xs text-muted-foreground">
          暂时不可用
        </span>
      </SidebarMenuItem>
    </SidebarMenu>
  );
}

function ReadyHistory() {
  const { status, isLoading, isLoadingMore, hasMore, reload, loadMore } =
    useThreadListStatus();
  const { catalog } = useProjectRuntime();
  const {
    selection,
    selectProject,
    store: selectionStore,
  } = useProjectSelection();
  const pathname = usePathname();
  const router = useRouter();
  const threads = useAuiState((state) => state.threads);
  const activeThreadMessages = useAuiState((state) => state.thread?.messages);
  const instantTitle = useMemo(
    () =>
      activeThreadMessages
        ? createThreadTitle(activeThreadMessages)
        : undefined,
    [activeThreadMessages],
  );
  const {
    expandedSet,
    visibleLimitsMap,
    projectLimits,
    open,
    toggle,
    expandMore,
  } = useProjectExpansion();
  const [loadingProjectId, setLoadingProjectId] = useState<string | null>(null);

  useEffect(() => {
    if (selection) open(selection.projectId);
  }, [open, selection]);

  const handleSelectThread = useCallback(
    (_threadId: string, group: ProjectThreadGroup) => {
      if (group.project) {
        open(group.project.id);
        selectProject(selectionFromProject(group.project));
      }
      if (pathname !== "/") {
        router.push("/");
      }
    },
    [open, pathname, router, selectProject],
  );

  const handleExpandMoreProject = useCallback(
    async (group: ProjectThreadGroup) => {
      if (!group.project) return;
      const projectId = group.project.id;
      const currentLimit =
        projectLimits[projectId] ?? PROJECT_THREAD_INITIAL_LIMIT;
      const nextLimit = currentLimit + PROJECT_THREAD_EXPAND_STEP;

      expandMore(projectId);

      if (group.threads.length < nextLimit && hasMore && !isLoadingMore) {
        setLoadingProjectId(projectId);
        try {
          await loadMore();
        } catch {
          // Ignore pagination error and preserve current UI state
        } finally {
          setLoadingProjectId(null);
        }
      }
    },
    [expandMore, hasMore, isLoadingMore, loadMore, projectLimits],
  );

  if (isLoading) return <LoadingHistory />;

  if (status === "error") {
    return (
      <SidebarMenu>
        <SidebarMenuItem>
          <span className="block px-2 py-1 text-xs text-muted-foreground">
            加载失败
          </span>
          <SidebarMenuButton
            onClick={() => void reload().catch(() => undefined)}
            render={<button type="button" />}
            tooltip="重试"
          >
            <RefreshCw aria-hidden="true" />
            <span>重试</span>
          </SidebarMenuButton>
        </SidebarMenuItem>
      </SidebarMenu>
    );
  }

  const threadItems = threads.threadItems.map((thread) => {
    const custom = (thread.custom ?? {}) as Record<string, unknown>;
    const binding = custom.projectId
      ? undefined
      : selectionStore.get(thread.id);
    const projectId =
      typeof custom.projectId === "string" && custom.projectId.length > 0
        ? custom.projectId
        : binding?.projectId;
    const workspaceBindingVersion =
      typeof custom.workspaceBindingVersion === "number"
        ? custom.workspaceBindingVersion
        : binding?.workspaceBindingVersion;
    const createdAt =
      typeof custom.createdAt === "string"
        ? new Date(custom.createdAt)
        : undefined;

    const effectiveTitle = hasThreadTitle(thread.title)
      ? thread.title
      : thread.id === threads.mainThreadId && instantTitle
        ? instantTitle
        : thread.title;

    return {
      ...thread,
      title: effectiveTitle,
      createdAt,
      custom: {
        ...custom,
        ...(projectId ? { projectId } : {}),
        ...(workspaceBindingVersion ? { workspaceBindingVersion } : {}),
      },
    };
  });

  const projection = projectThreadProjection({
    projects: catalog.activeProjects,
    threadItems,
    activeThreadId: threads.mainThreadId,
    expandedProjectIds: expandedSet,
    projectVisibleLimits: visibleLimitsMap,
  });

  return (
    <ProjectThreadTree
      projection={projection}
      hasMore={hasMore}
      isLoadingMore={isLoadingMore}
      loadingProjectId={loadingProjectId}
      onToggleProject={(group) => {
        if (!group.project) return;
        toggle(group.project.id);
        if (!group.expanded && group.threads.length === 0 && hasMore) {
          void loadMore().catch(() => undefined);
        }
      }}
      onExpandMoreProject={handleExpandMoreProject}
      onSelectThread={handleSelectThread}
    />
  );
}
