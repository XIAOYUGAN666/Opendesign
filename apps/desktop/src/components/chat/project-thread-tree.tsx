"use client";

import {
  ChevronDown,
  ChevronRight,
  FolderClosed,
  FolderOpen,
  MessageSquare,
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

export type ProjectThreadTreeProps = {
  readonly projection: ProjectThreadProjection;
  readonly hasMore: boolean;
  readonly isLoadingMore: boolean;
  readonly onToggleProject: (group: ProjectThreadGroup) => void;
  readonly onShowAllProject: (group: ProjectThreadGroup) => void;
  readonly onLoadMore: () => void;
};

function GroupThreadItem({ group }: { group: ProjectThreadGroup }) {
  const currentThread = useAuiState((state) => state.threadListItem);
  if (
    !currentThread ||
    !group.visibleThreads.some((thread) => thread.id === currentThread.id)
  ) {
    return null;
  }

  return (
    <SidebarMenuItem>
      <ThreadListItemPrimitive.Root className="group/thread-item contents">
        <SidebarMenuButton
          className="group-data-[active=true]/thread-item:bg-sidebar-accent group-data-[active=true]/thread-item:font-medium group-data-[active=true]/thread-item:text-sidebar-accent-foreground"
          disabled={group.readOnly && group.kind !== "legacy"}
          aria-disabled={
            group.readOnly && group.kind !== "legacy" ? true : undefined
          }
          render={<ThreadListItemPrimitive.Trigger />}
          tooltip={group.readOnly ? "正在迁移" : "线程对话"}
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

function ProjectGroupHeader({
  group,
  onToggle,
}: {
  readonly group: ProjectThreadGroup;
  readonly onToggle: () => void;
}) {
  const canToggle = group.kind === "project";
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
  onToggle,
  onShowAll,
}: {
  readonly group: ProjectThreadGroup;
  readonly onToggle: () => void;
  readonly onShowAll: () => void;
}) {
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
          {group.hiddenLoadedCount > 0 ? (
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton
                  type="button"
                  onClick={onShowAll}
                  tooltip="展开显示"
                >
                  <span>展开显示</span>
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
  onToggleProject,
  onShowAllProject,
  onLoadMore,
}: ProjectThreadTreeProps) {
  return (
    <ThreadListPrimitive.Root className="contents">
      <div data-testid="project-thread-tree" className="grid gap-3">
        {projection.activeGroups.map((group) => (
          <ProjectGroup
            key={group.key}
            group={group}
            onToggle={() => onToggleProject(group)}
            onShowAll={() => onShowAllProject(group)}
          />
        ))}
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
                      kind: "project",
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
        {hasMore ? (
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                disabled={isLoadingMore}
                type="button"
                onClick={onLoadMore}
                tooltip="加载更多"
              >
                <span>{isLoadingMore ? "正在加载…" : "加载更多"}</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        ) : null}
      </div>
    </ThreadListPrimitive.Root>
  );
}
