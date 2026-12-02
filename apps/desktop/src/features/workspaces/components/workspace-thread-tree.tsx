"use client";

import {
  Clock,
  FolderClosed,
  MoreHorizontal,
  Pencil,
  Trash2,
} from "lucide-react";
import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import { useState } from "react";
import { useThreadLoading } from "@/features/chat/components/thread-loading-context";

import {
  UNGROUPED_THREAD_GROUP_KEY,
  type WorkspaceThreadGroup,
  type WorkspaceThreadProjection,
} from "@/features/workspaces/workspace-thread-projection";
import {
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SidebarTitle } from "@/features/chat/components/sidebar-title";
import {
  ThreadItemLoader,
  formatThreadTime,
} from "@/features/chat/components/thread-item-loader";

import {
  WorkspaceGroupHeader,
  type WorkspaceEditActions,
} from "./workspace-group-header";

export type WorkspaceThreadTreeProps = WorkspaceEditActions & {
  readonly projection: WorkspaceThreadProjection;
  readonly hasMore: boolean;
  readonly isLoadingMore: boolean;
  readonly loadingWorkspaceId?: string | null;
  readonly onToggleWorkspace: (group: WorkspaceThreadGroup) => void;
  readonly onExpandMoreWorkspace?: (group: WorkspaceThreadGroup) => void;
  readonly onShowAllWorkspace?: (group: WorkspaceThreadGroup) => void;
  readonly onLoadMore?: () => void;
  readonly onSelectThread?: (
    threadId: string,
    group: WorkspaceThreadGroup,
  ) => void;
};

function GroupThreadItem({
  group,
  onSelectThread,
}: {
  readonly group: WorkspaceThreadGroup;
  readonly onSelectThread?: (
    threadId: string,
    group: WorkspaceThreadGroup,
  ) => void;
}) {
  const aui = useAui();
  const threadLoading = useThreadLoading();
  const currentThread = useAuiState((state) => state.threadListItem);
  const [isRenameOpen, setIsRenameOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [renameTitle, setRenameTitle] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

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
  const threadTitle = currentThread.title ?? matchingThread?.title ?? "新对话";
  const folderName = group.label;
  const timeDisplay = formatThreadTime(matchingThread?.lastMessageAt);

  const handleOpenRename = () => {
    setRenameTitle(threadTitle);
    setIsRenameOpen(true);
  };

  const handleRenameSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const trimmed = renameTitle.trim();
    if (!trimmed || trimmed === threadTitle) {
      setIsRenameOpen(false);
      return;
    }
    try {
      setIsSaving(true);
      await aui.threads.item({ id: currentThread.id }).rename(trimmed);
      setIsRenameOpen(false);
    } catch {
      // Keep dialog open on failure so user can retry
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteConfirm = async () => {
    try {
      setIsDeleting(true);
      await aui.threads.item({ id: currentThread.id }).delete();
      setIsDeleteOpen(false);
    } catch {
      // Keep dialog open on failure
    } finally {
      setIsDeleting(false);
    }
  };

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
                onClickCapture={(event) => {
                  if (!group.readOnly) {
                    if (threadLoading) event.preventDefault();
                    onSelectThread?.(currentThread.id, group);
                    if (threadLoading) {
                      void threadLoading.selectThread(currentThread.id);
                    }
                  }
                }}
              />
            }
          >
            {isRunning ? (
              <ThreadItemLoader />
            ) : (
              <span aria-hidden="true" className="size-4 shrink-0 block" />
            )}
            <SidebarTitle>{threadTitle}</SidebarTitle>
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

        {!group.readOnly && (
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <SidebarMenuAction
                  showOnHover
                  disabled={isRunning}
                  aria-disabled={isRunning || undefined}
                  aria-label="更多操作"
                >
                  <MoreHorizontal aria-hidden="true" />
                </SidebarMenuAction>
              }
            />
            <DropdownMenuContent side="right" align="start">
              <DropdownMenuItem onClick={handleOpenRename}>
                <Pencil aria-hidden="true" />
                <span>重命名</span>
              </DropdownMenuItem>
              <DropdownMenuItem
                variant="destructive"
                onClick={() => setIsDeleteOpen(true)}
              >
                <Trash2 aria-hidden="true" />
                <span>删除</span>
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}

        <Dialog open={isRenameOpen} onOpenChange={setIsRenameOpen}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>重命名对话</DialogTitle>
              <DialogDescription>请输入新的对话标题。</DialogDescription>
            </DialogHeader>
            <form onSubmit={handleRenameSubmit} className="grid gap-4">
              <Input
                value={renameTitle}
                onChange={(e) => setRenameTitle(e.target.value)}
                placeholder="对话名称"
                autoFocus
                disabled={isSaving}
              />
              <DialogFooter>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setIsRenameOpen(false)}
                  disabled={isSaving}
                >
                  取消
                </Button>
                <Button
                  type="submit"
                  disabled={isSaving || !renameTitle.trim()}
                >
                  {isSaving ? "正在保存…" : "保存"}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>

        <AlertDialog open={isDeleteOpen} onOpenChange={setIsDeleteOpen}>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>删除对话</AlertDialogTitle>
              <AlertDialogDescription>
                确定要删除该对话吗？删除后将无法恢复。
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel disabled={isDeleting}>取消</AlertDialogCancel>
              <AlertDialogAction
                variant="destructive"
                onClick={handleDeleteConfirm}
                disabled={isDeleting}
              >
                {isDeleting ? "正在删除…" : "确认删除"}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </ThreadListItemPrimitive.Root>
    </SidebarMenuItem>
  );
}

function WorkspaceGroup({
  onRenameWorkspace,
  onRemoveWorkspace,
  group,
  hasMore,
  isLoadingMore,
  isGroupLoading,
  onToggle,
  onExpandMore,
  onSelectThread,
}: WorkspaceEditActions & {
  readonly group: WorkspaceThreadGroup;
  readonly hasMore: boolean;
  readonly isLoadingMore: boolean;
  readonly isGroupLoading: boolean;
  readonly onToggle: () => void;
  readonly onExpandMore: () => void;
  readonly onSelectThread?: (
    threadId: string,
    group: WorkspaceThreadGroup,
  ) => void;
}) {
  const canExpandMore = group.hiddenLoadedCount > 0 || hasMore;

  return (
    <section
      aria-label={group.label}
      data-workspace-group={group.key}
      className="grid gap-1"
    >
      <SidebarMenu>
        <WorkspaceGroupHeader
          group={group}
          onToggle={onToggle}
          onRenameWorkspace={onRenameWorkspace}
          onRemoveWorkspace={onRemoveWorkspace}
        />
      </SidebarMenu>
      {group.expanded ? (
        <>
          {group.empty ? (
            <p className="px-8 py-1 text-xs text-muted-foreground">暂无聊天</p>
          ) : (
            <SidebarMenu>
              <ThreadListPrimitive.Items>
                {() => (
                  <GroupThreadItem
                    group={group}
                    onSelectThread={onSelectThread}
                  />
                )}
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

export function WorkspaceThreadTree({
  onRenameWorkspace,
  onRemoveWorkspace,
  projection,
  hasMore,
  isLoadingMore,
  loadingWorkspaceId,
  onToggleWorkspace,
  onExpandMoreWorkspace,
  onShowAllWorkspace,
  onLoadMore,
  onSelectThread,
}: WorkspaceThreadTreeProps) {
  const handleExpandMore =
    onExpandMoreWorkspace ?? onShowAllWorkspace ?? onLoadMore;

  return (
    <ThreadListPrimitive.Root className="contents">
      <div data-testid="workspace-thread-tree" className="grid gap-3">
        {projection.activeGroups.map((group) => {
          const isGroupLoading =
            loadingWorkspaceId ===
              (group.workspace?.id ?? UNGROUPED_THREAD_GROUP_KEY) ||
            (!loadingWorkspaceId && isLoadingMore);

          return (
            <WorkspaceGroup
              onRenameWorkspace={onRenameWorkspace}
              onRemoveWorkspace={onRemoveWorkspace}
              key={group.key}
              group={group}
              hasMore={hasMore}
              isLoadingMore={isLoadingMore}
              isGroupLoading={isGroupLoading}
              onToggle={() => onToggleWorkspace(group)}
              onExpandMore={() => handleExpandMore?.(group)}
              onSelectThread={onSelectThread}
            />
          );
        })}
        {projection.archivedThreads.length > 0 ? (
          <section aria-label="已归档" data-workspace-group="archived">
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
                      workspace: null,
                      threads: projection.archivedThreads,
                      visibleThreads: projection.archivedThreads,
                      hiddenLoadedCount: 0,
                      expanded: true,
                      empty: projection.archivedThreads.length === 0,
                      readOnly: true,
                    }}
                    onSelectThread={onSelectThread}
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
