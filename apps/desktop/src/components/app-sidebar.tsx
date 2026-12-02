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

import { useThreadListStatus } from "@/features/chat/MyAssistant";
import { useAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { useWorkspaceRuntime } from "@/features/workspaces/runtime";
import { useWorkspaceSelection } from "@/features/workspaces/hooks/use-workspace-selection";
import { useThreadLoading } from "@/features/chat/components/thread-loading-context";
import type { AgentServerLifecycleState } from "@/lib/backend/lifecycle/use-agent-server-lifecycle";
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
import { useWorkspaceActions } from "@/features/workspaces/hooks/use-workspace-actions";
import { WorkspaceThreadTree } from "@/features/workspaces/components/workspace-thread-tree";
import {
  UNGROUPED_THREAD_GROUP_KEY,
  WORKSPACE_THREAD_EXPAND_STEP,
  WORKSPACE_THREAD_INITIAL_LIMIT,
  workspaceThreadProjection,
  type WorkspaceThreadGroup,
} from "@/features/workspaces/workspace-thread-projection";
import { selectionFromWorkspace } from "@/features/workspaces/workspace-selection-store";
import {
  createThreadTitle,
  hasThreadTitle,
} from "@/features/chat/threads/thread-title";
const WORKSPACE_EXPANSION_STORAGE_KEY = "sidebar.workspace-expansion.v2";
const PREVIOUS_WORKSPACE_EXPANSION_STORAGE_KEY =
  "sidebar.workspace-expansion.v1";
const subscribeToHydration = () => () => undefined;
const getClientHydrationSnapshot = () => true;
const getServerHydrationSnapshot = () => false;

function readWorkspaceIds(storageKey: string): string[] | null {
  if (typeof window === "undefined") return null;
  try {
    const parsed: unknown = JSON.parse(
      window.localStorage.getItem(storageKey) ?? "null",
    );
    return Array.isArray(parsed)
      ? parsed.filter(
          (workspaceId): workspaceId is string =>
            typeof workspaceId === "string" && workspaceId.length > 0,
        )
      : null;
  } catch {
    return null;
  }
}

function writeWorkspaceIds(
  storageKey: string,
  workspaceIds: readonly string[],
) {
  try {
    window.localStorage.setItem(storageKey, JSON.stringify(workspaceIds));
  } catch {
    // Sidebar preferences are optional and never gate history.
  }
}

function useWorkspaceExpansion() {
  const [expandedWorkspaceIds, setExpandedWorkspaceIds] = useState(
    () =>
      readWorkspaceIds(WORKSPACE_EXPANSION_STORAGE_KEY) ?? [
        ...(readWorkspaceIds(PREVIOUS_WORKSPACE_EXPANSION_STORAGE_KEY) ?? []),
        UNGROUPED_THREAD_GROUP_KEY,
      ],
  );
  const [workspaceLimits, setWorkspaceLimits] = useState<
    Record<string, number>
  >({});

  const expandedSet = useMemo(
    () => new Set(expandedWorkspaceIds),
    [expandedWorkspaceIds],
  );
  const visibleLimitsMap = useMemo(
    () => new Map(Object.entries(workspaceLimits)),
    [workspaceLimits],
  );

  const open = useCallback((workspaceId: string) => {
    setExpandedWorkspaceIds((current) => {
      if (current.includes(workspaceId)) return current;
      const next = [...current, workspaceId];
      writeWorkspaceIds(WORKSPACE_EXPANSION_STORAGE_KEY, next);
      return next;
    });
  }, []);

  const toggle = useCallback((workspaceId: string) => {
    setExpandedWorkspaceIds((current) => {
      const wasOpen = current.includes(workspaceId);
      const next = wasOpen
        ? current.filter((id) => id !== workspaceId)
        : [...current, workspaceId];
      writeWorkspaceIds(WORKSPACE_EXPANSION_STORAGE_KEY, next);
      if (wasOpen) {
        // 折叠即重置：收起项目时，重置回初始 20 个
        setWorkspaceLimits((currentLimits) => {
          if (!(workspaceId in currentLimits)) return currentLimits;
          const nextLimits = { ...currentLimits };
          delete nextLimits[workspaceId];
          return nextLimits;
        });
      }
      return next;
    });
  }, []);

  const expandMore = useCallback(
    (workspaceId: string) => {
      open(workspaceId);
      setWorkspaceLimits((current) => {
        const currentLimit =
          current[workspaceId] ?? WORKSPACE_THREAD_INITIAL_LIMIT;
        return {
          ...current,
          [workspaceId]: currentLimit + WORKSPACE_THREAD_EXPAND_STEP,
        };
      });
    },
    [open],
  );

  return {
    expandedSet,
    visibleLimitsMap,
    workspaceLimits,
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
        <NewChatGroup ready={isReady} />
        <WorkspaceHistoryGroup phase={state.phase} />
      </SidebarContent>
    </Sidebar>
  );
}

function NewChatGroup({ ready }: { ready: boolean }) {
  const pathname = usePathname();
  const isChatPage = pathname === "/";
  return (
    <SidebarGroup>
      <SidebarMenu>
        <SidebarMenuItem>
          {ready ? (
            <ReadyNewChatButton />
          ) : (
            <SidebarMenuButton
              isActive={isChatPage}
              render={
                <Link href="/" aria-current={isChatPage ? "page" : undefined} />
              }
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

function ReadyNewChatButton() {
  const threadLoading = useThreadLoading();
  const { reset } = useWorkspaceSelection();
  const pathname = usePathname();
  const router = useRouter();
  const isNewThread = useAuiState(
    (state) => state.threads.newThreadId === state.threads.mainThreadId,
  );
  const isActive = pathname === "/" && isNewThread;
  return (
    <SidebarMenuButton
      isActive={isActive}
      render={
        <ThreadListPrimitive.New
          data-active={isActive ? "" : undefined}
          aria-current={isActive ? "page" : undefined}
        />
      }
      onClickCapture={(event) => {
        if (threadLoading) {
          event.preventDefault();
        }
        reset();
        if (threadLoading) void threadLoading.newThread();
        if (pathname !== "/") router.push("/");
      }}
      tooltip="新对话"
    >
      <SquarePen aria-hidden="true" />
      <span>新对话</span>
    </SidebarMenuButton>
  );
}

function WorkspaceHistoryGroup({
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
  const workspaceActions = useWorkspaceActions();
  const { status, isLoading, isLoadingMore, hasMore, reload, loadMore } =
    useThreadListStatus();
  const { catalog } = useWorkspaceRuntime();
  const {
    selection,
    selectWorkspace,
    store: selectionStore,
  } = useWorkspaceSelection();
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
    workspaceLimits,
    open,
    toggle,
    expandMore,
  } = useWorkspaceExpansion();
  const [loadingWorkspaceId, setLoadingWorkspaceId] = useState<string | null>(
    null,
  );

  useEffect(() => {
    if (selection) open(selection.workspaceId);
  }, [open, selection]);

  const handleSelectThread = useCallback(
    (_threadId: string, group: WorkspaceThreadGroup) => {
      if (group.workspace) {
        open(group.workspace.id);
        selectWorkspace(selectionFromWorkspace(group.workspace));
      }
      if (pathname !== "/") {
        router.push("/");
      }
    },
    [open, pathname, router, selectWorkspace],
  );

  const handleExpandMoreWorkspace = useCallback(
    async (group: WorkspaceThreadGroup) => {
      const workspaceId = group.workspace?.id ?? UNGROUPED_THREAD_GROUP_KEY;
      const currentLimit =
        workspaceLimits[workspaceId] ?? WORKSPACE_THREAD_INITIAL_LIMIT;
      const nextLimit = currentLimit + WORKSPACE_THREAD_EXPAND_STEP;

      expandMore(workspaceId);

      if (group.threads.length < nextLimit && hasMore && !isLoadingMore) {
        setLoadingWorkspaceId(workspaceId);
        try {
          await loadMore();
        } catch {
          // Ignore pagination error and preserve current UI state
        } finally {
          setLoadingWorkspaceId(null);
        }
      }
    },
    [expandMore, hasMore, isLoadingMore, loadMore, workspaceLimits],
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
    const binding = custom.workspaceId
      ? undefined
      : selectionStore.get(thread.id);
    const workspaceId =
      typeof custom.workspaceId === "string" && custom.workspaceId.length > 0
        ? custom.workspaceId
        : binding?.workspaceId;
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
        ...(workspaceId ? { workspaceId } : {}),
        ...(workspaceBindingVersion ? { workspaceBindingVersion } : {}),
      },
    };
  });

  const projection = workspaceThreadProjection({
    workspaces: catalog.activeWorkspaces,
    threadItems,
    activeThreadId: threads.mainThreadId,
    expandedWorkspaceIds: expandedSet,
    workspaceVisibleLimits: visibleLimitsMap,
  });

  return (
    <WorkspaceThreadTree
      onRenameWorkspace={workspaceActions.rename}
      onRemoveWorkspace={(id) => workspaceActions.setListed(id, false)}
      projection={projection}
      hasMore={hasMore}
      isLoadingMore={isLoadingMore}
      loadingWorkspaceId={loadingWorkspaceId}
      onToggleWorkspace={(group) => {
        toggle(group.workspace?.id ?? UNGROUPED_THREAD_GROUP_KEY);
        if (!group.expanded && group.threads.length === 0 && hasMore) {
          void loadMore().catch(() => undefined);
        }
      }}
      onExpandMoreWorkspace={handleExpandMoreWorkspace}
      onSelectThread={handleSelectThread}
    />
  );
}
