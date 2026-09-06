"use client";

import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
} from "@assistant-ui/react";
import {
  FolderClosed,
  FolderOpen,
  MessageSquare,
  RefreshCw,
  SquarePen,
} from "lucide-react";
import { useSyncExternalStore } from "react";

import {
  useAgentServerRuntime,
  useThreadListStatus,
} from "@/components/MyAssistant";
import type { AgentServerLifecycleState } from "@/hooks/use-agent-server-lifecycle";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
  SidebarTrigger,
} from "@/components/ui/sidebar";
const HISTORY_OPEN_STORAGE_KEY = "sidebar.history-open.v1";
const historyOpenListeners = new Set<() => void>();
const subscribeToHydration = () => () => undefined;
const getClientHydrationSnapshot = () => true;
const getServerHydrationSnapshot = () => false;

function readHistoryOpenState() {
  if (typeof window === "undefined") {
    return true;
  }

  try {
    return window.localStorage.getItem(HISTORY_OPEN_STORAGE_KEY) !== "false";
  } catch {
    return true;
  }
}

function subscribeToHistoryOpenState(listener: () => void) {
  historyOpenListeners.add(listener);
  return () => historyOpenListeners.delete(listener);
}

function setHistoryOpenState(open: boolean) {
  try {
    window.localStorage.setItem(HISTORY_OPEN_STORAGE_KEY, String(open));
  } catch {
    // localStorage can be unavailable in restricted webviews.
  }

  for (const listener of historyOpenListeners) {
    listener();
  }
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
        <HistoryGroup phase={state.phase} />
      </SidebarContent>
    </Sidebar>
  );
}

function NewConversationGroup({ ready }: { ready: boolean }) {
  return (
    <SidebarGroup>
      <SidebarMenu>
        <SidebarMenuItem>
          {ready ? (
            <SidebarMenuButton
              render={<ThreadListPrimitive.New />}
              tooltip="新对话"
            >
              <SquarePen aria-hidden="true" />
              <span>新对话</span>
            </SidebarMenuButton>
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
      </SidebarMenu>
    </SidebarGroup>
  );
}

function HistoryGroup({
  phase,
}: {
  phase: AgentServerLifecycleState["phase"];
}) {
  const open = useSyncExternalStore(
    subscribeToHistoryOpenState,
    readHistoryOpenState,
    () => true,
  );

  return (
    <SidebarGroup>
      <Collapsible onOpenChange={setHistoryOpenState} open={open}>
        <SidebarMenu>
          <SidebarMenuItem>
            <CollapsibleTrigger
              aria-label="历史记录"
              render={<SidebarMenuButton tooltip="历史记录" />}
            >
              {open ? (
                <FolderOpen aria-hidden="true" />
              ) : (
                <FolderClosed aria-hidden="true" />
              )}
              <span>历史记录</span>
            </CollapsibleTrigger>
          </SidebarMenuItem>
        </SidebarMenu>
        <CollapsibleContent className="group-data-[collapsible=icon]:hidden">
          <SidebarGroupContent className="pt-3">
            {phase === "ready" ? (
              <ReadyHistory />
            ) : phase === "failed" ? (
              <UnavailableHistory />
            ) : (
              <LoadingHistory />
            )}
          </SidebarGroupContent>
        </CollapsibleContent>
      </Collapsible>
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
    <SidebarMenu aria-label="历史记录加载中">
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
  const { status, isLoading, isLoadingMore, hasMore, reload } =
    useThreadListStatus();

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

  return (
    <ThreadListPrimitive.Root className="contents">
      <SidebarMenu>
        <ThreadListPrimitive.Items>
          {() => <ThreadHistoryItem />}
        </ThreadListPrimitive.Items>
        {hasMore ? (
          <SidebarMenuItem>
            <SidebarMenuButton
              disabled={isLoadingMore}
              render={<ThreadListPrimitive.LoadMore />}
              tooltip="加载更多"
            >
              <span>加载更多</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        ) : null}
      </SidebarMenu>
    </ThreadListPrimitive.Root>
  );
}

function ThreadHistoryItem() {
  return (
    <SidebarMenuItem>
      <ThreadListItemPrimitive.Root className="group/thread-item contents">
        <SidebarMenuButton
          className="group-data-[active=true]/thread-item:bg-sidebar-accent group-data-[active=true]/thread-item:font-medium group-data-[active=true]/thread-item:text-sidebar-accent-foreground"
          render={<ThreadListItemPrimitive.Trigger />}
          tooltip="线程对话"
        >
          <MessageSquare aria-hidden="true" />
          <span>
            <ThreadListItemPrimitive.Title fallback="新对话…" />
          </span>
        </SidebarMenuButton>
      </ThreadListItemPrimitive.Root>
    </SidebarMenuItem>
  );
}
