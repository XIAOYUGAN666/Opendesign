"use client";

import {
  ChevronDown,
  ChevronRight,
  Clock,
  FolderClosed,
  FolderOpen,
} from "lucide-react";
import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
  useAuiState,
} from "@assistant-ui/react";

import type {
  ProjectThreadGroup,
  ProjectThreadProjection,
} from "@/lib/projects/project-thread-projection";
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  ThreadItemLoader,
  formatThreadTime,
} from "@/components/chat/thread-item-loader";

export type ProjectThreadTreeProps = {
  readonly projection: ProjectThreadProjection;
  readonly hasMore: boolean;
  readonly isLoadingMore: boolean;
  readonly loadingProjectId?: string | null;
  readonly onToggleProject: (group: ProjectThreadGroup) => void;
  readonly onExpandMoreProject?: (group: ProjectThreadGroup) => void;
  readonly onShowAllProject?: (group: ProjectThreadGroup) => void;
  readonly onLoadMore?: () => void;
};

function GroupThreadItem({ group }: { group: ProjectThreadGroup }) {
  const currentThread = useAuiState((state) => state.threadListItem);
  if (
    !currentThread ||
    !group.visibleThreads.some((thread) => thread.id === currentThread.id)
  ) {
    return null;
  }

  const matchingThread = group.visibleThreads.find(
    (thread) => thread.id === currentThread.id,
  );
  const isRunning = Boolean(
    currentThread.isRunning ?? matchingThread?.isRunning,
  );
  const threadTitle = currentThread.title ?? matchingThread?.title ?? "新对话…";
  const folderName = group.label;
  const timeDisplay = formatThreadTime(matchingThread?.lastMessageAt);

  return (
    <SidebarMenuItem>
      <ThreadListItemPrimitive.Root className="group/thread-item contents">
        <Tooltip>
          <TooltipTrigger
            render={
              <SidebarMenuButton
                className="group-data-[active=true]/thread-item:bg-sidebar-accent group-data-[active=true]/thread-item:font-medium group-data-[active=true]/thread-item:text-sidebar-accent-foreground"
                disabled={group.readOnly}
                aria-disabled={group.readOnly || undefined}
                render={<ThreadListItemPrimitive.Trigger />}
              />
            }
          >
            {isRunning ? (
              <ThreadItemLoader />
            ) : (
              <span aria-hidden="true" className="size-4 shrink-0 block" />
            )}
            <span className="min-w-0 flex-1 truncate text-left">
              <ThreadListItemPrimitive.Title fallback="新对话…" />
            </span>
          </TooltipTrigger>
          <TooltipContent
            side="right"
            align="center"
            sideOffset={8}
            className="z-50 flex max-w-xs flex-col items-start gap-1.5 rounded-lg border border-border bg-popover p-2.5 text-xs text-popover-foreground shadow-md"
            arrowClassName="bg-popover fill-popover border-l border-b border-border"
          >
            <div className="line-clamp-2 font-medium leading-snug text-foreground">
              {threadTitle}
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <FolderClosed className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">{folderName}</span>
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <Clock className="size-3.5 shrink-0" aria-hidden="true" />
              <span>{timeDisplay}</span>
            </div>
          </TooltipContent>
        </Tooltip>
      </ThreadListItemPrimitive.Root>
    </SidebarMenuItem>
  );
}

function ProjectGroupHeader({
  group,
  onToggle,
}: {
  readonly group: ProjectThreadGroup;
  readonly onToggle: () => void;
}) {
  const canToggle = group.project !== null && !group.readOnly;
  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        type="button"
        disabled={!canToggle}
        aria-disabled={!canToggle || undefined}
        aria-expanded={canToggle ? group.expanded : undefined}
        onClick={canToggle ? onToggle : undefined}
        tooltip={group.label}
      >
        {group.expanded ? (
          <FolderOpen aria-hidden="true" />
        ) : (
          <FolderClosed aria-hidden="true" />
        )}
        <span className="min-w-0 flex-1 truncate text-left">{group.label}</span>
        {canToggle ? (
          group.expanded ? (
            <ChevronDown aria-hidden="true" className="size-3.5" />
          ) : (
            <ChevronRight aria-hidden="true" className="size-3.5" />
          )
        ) : null}
      </SidebarMenuButton>
    </SidebarMenuItem>
  );
}

function ProjectGroup({
  group,
  hasMore,
  isLoadingMore,
  isGroupLoading,
  onToggle,
  onExpandMore,
}: {
  readonly group: ProjectThreadGroup;
  readonly hasMore: boolean;
  readonly isLoadingMore: boolean;
  readonly isGroupLoading: boolean;
  readonly onToggle: () => void;
  readonly onExpandMore: () => void;
}) {
  const canExpandMore = group.hiddenLoadedCount > 0 || hasMore;

  return (
    <section
      aria-label={group.label}
      data-project-group={group.key}
      className="grid gap-1"
    >
      <SidebarMenu>
        <ProjectGroupHeader group={group} onToggle={onToggle} />
      </SidebarMenu>
      {group.expanded ? (
        <>
          {group.empty ? (
            <p className="px-8 py-1 text-xs text-muted-foreground">暂无聊天</p>
          ) : (
            <SidebarMenu>
              <ThreadListPrimitive.Items>
                {() => <GroupThreadItem group={group} />}
              </ThreadListPrimitive.Items>
            </SidebarMenu>
          )}
          {canExpandMore ? (
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton
                  type="button"
                  disabled={isLoadingMore}
                  onClick={onExpandMore}
                  className="text-muted-foreground/75 hover:text-foreground/75 hover:bg-sidebar-accent/50"
                  tooltip="展开显示"
                >
                  <span aria-hidden="true" className="size-4 shrink-0 block" />
                  <span className="min-w-0 flex-1 truncate text-left">
                    {isLoadingMore && isGroupLoading ? "正在加载…" : "展开显示"}
                  </span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          ) : null}
        </>
      ) : null}
    </section>
  );
}

export function ProjectThreadTree({
  projection,
  hasMore,
  isLoadingMore,
  loadingProjectId,
  onToggleProject,
  onExpandMoreProject,
  onShowAllProject,
  onLoadMore,
}: ProjectThreadTreeProps) {
  const handleExpandMore = onExpandMoreProject ?? onShowAllProject ?? onLoadMore;

  return (
    <ThreadListPrimitive.Root className="contents">
      <div data-testid="project-thread-tree" className="grid gap-3">
        {projection.activeGroups.map((group) => {
          const isGroupLoading =
            Boolean(group.project && loadingProjectId === group.project.id) ||
            (!loadingProjectId && isLoadingMore);

          return (
            <ProjectGroup
              key={group.key}
              group={group}
              hasMore={hasMore}
              isLoadingMore={isLoadingMore}
              isGroupLoading={isGroupLoading}
              onToggle={() => onToggleProject(group)}
              onExpandMore={() => handleExpandMore?.(group)}
            />
          );
        })}
        {projection.archivedThreads.length > 0 ? (
          <section aria-label="已归档" data-project-group="archived">
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton disabled tooltip="已归档">
                  <FolderClosed aria-hidden="true" />
                  <span>已归档</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
              <ThreadListPrimitive.Items>
                {() => (
                  <GroupThreadItem
                    group={{
                      key: "archived",
                      label: "已归档",
                      project: null,
                      threads: projection.archivedThreads,
                      visibleThreads: projection.archivedThreads,
                      hiddenLoadedCount: 0,
                      expanded: true,
                      empty: projection.archivedThreads.length === 0,
                      readOnly: true,
                    }}
                  />
                )}
              </ThreadListPrimitive.Items>
            </SidebarMenu>
          </section>
        ) : null}
      </div>
    </ThreadListPrimitive.Root>
  );
}
