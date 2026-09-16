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
import { projectThreadProjection } from "@/lib/projects/project-thread-projection";
const PROJECT_EXPANSION_STORAGE_KEY = "sidebar.project-expansion.v1";
const PROJECT_FULL_EXPANSION_STORAGE_KEY = "sidebar.project-full-expansion.v1";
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
  const [fullyExpandedProjectIds, setFullyExpandedProjectIds] = useState(() =>
    readProjectIds(PROJECT_FULL_EXPANSION_STORAGE_KEY),
  );
  const expandedSet = useMemo(
    () => new Set(expandedProjectIds),
    [expandedProjectIds],
  );
  const fullyExpandedSet = useMemo(
    () => new Set(fullyExpandedProjectIds),
    [fullyExpandedProjectIds],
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
        setFullyExpandedProjectIds((currentFullyExpanded) => {
          const nextFullyExpanded = currentFullyExpanded.filter(
            (id) => id !== projectId,
          );
          if (nextFullyExpanded.length !== currentFullyExpanded.length) {
            writeProjectIds(
              PROJECT_FULL_EXPANSION_STORAGE_KEY,
              nextFullyExpanded,
            );
          }
          return nextFullyExpanded;
        });
      }
      return next;
    });
  }, []);
  const showAll = useCallback(
    (projectId: string) => {
      open(projectId);
      setFullyExpandedProjectIds((current) => {
        if (current.includes(projectId)) return current;
        const next = [...current, projectId];
        writeProjectIds(PROJECT_FULL_EXPANSION_STORAGE_KEY, next);
        return next;
      });
    },
    [open],
  );
  return { expandedSet, fullyExpandedSet, open, toggle, showAll };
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
            isActive={pathname === "/plugins"}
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
  const { selection, store: selectionStore } = useProjectSelection();
  const threads = useAuiState((state) => state.threads);
  const { expandedSet, fullyExpandedSet, open, toggle, showAll } =
    useProjectExpansion();

  useEffect(() => {
    if (selection) open(selection.projectId);
  }, [open, selection]);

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
    if (thread.custom?.projectId) return thread;
    const binding = selectionStore.get(thread.id);
    if (!binding) return thread;
    return {
      ...thread,
      custom: {
        ...thread.custom,
        projectId: binding.projectId,
        workspaceBindingVersion: binding.workspaceBindingVersion,
      },
    };
  });

  const projection = projectThreadProjection({
    projects: catalog.activeProjects,
    threadItems,
    activeThreadId: threads.mainThreadId,
    expandedProjectIds: expandedSet,
    fullyExpandedProjectIds: fullyExpandedSet,
  });

  return (
    <ProjectThreadTree
      projection={projection}
      hasMore={hasMore}
      isLoadingMore={isLoadingMore}
      onToggleProject={(group) => {
        if (!group.project) return;
        toggle(group.project.id);
        if (!group.expanded && group.hiddenLoadedCount === 0 && hasMore) {
          void loadMore().catch(() => undefined);
        }
      }}
      onShowAllProject={(group) => {
        if (!group.project) return;
        showAll(group.project.id);
      }}
      onLoadMore={() => void loadMore().catch(() => undefined)}
    />
  );
}
