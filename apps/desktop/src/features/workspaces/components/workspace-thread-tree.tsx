"use client";

import {
  ChevronRight,
  Clock,
  FolderClosed,
  FolderOpen,
  Mail,
  MailOpen,
  MessageCircle,
  MoreHorizontal,
  Pencil,
  Pin,
  PinOff,
  Trash2,
} from "lucide-react";
import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import {
  createContext,
  useContext,
  useId,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import { useThreadLoading } from "@/features/chat/components/thread-loading-context";
import { openWorkspaceFolder } from "@/features/workspaces/desktop-client";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";
import { selectionFromRemoteCustom } from "@/features/workspaces/workspace-selection-store";
import type {
  SidebarSection,
  useWorkspaceSidebarPreferences,
} from "@/features/workspaces/workspace-sidebar-preferences";

import {
  threadPreferenceId,
  type WorkspaceThreadGroup,
  type WorkspaceThreadItem,
  type WorkspaceThreadProjection,
} from "@/features/workspaces/workspace-thread-projection";
import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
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
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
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
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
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
  readonly onToggleWorkspace: (group: WorkspaceThreadGroup) => void;
  readonly onExpandMoreWorkspace?: (group: WorkspaceThreadGroup) => void;
  readonly onSelectThread: (workspaceId: string | undefined) => void;
  readonly onNewWorkspaceChat: (workspace: WorkspaceSummary) => void;
  readonly history: ReturnType<typeof useWorkspaceSidebarPreferences>;
};

const ThreadRowContext = createContext<{
  thread: WorkspaceThreadItem;
  readOnly: boolean;
  pinned: boolean;
} | null>(null);

const ThreadTreeContext = createContext<{
  history: WorkspaceThreadTreeProps["history"];
  onSelectThread: WorkspaceThreadTreeProps["onSelectThread"];
  workspaces: ReadonlyMap<string, WorkspaceSummary>;
  threadWorkspaceIds: WorkspaceThreadProjection["threadWorkspaceIds"];
  threadIndices: ReadonlyMap<string, number>;
  archivedIndices: ReadonlyMap<string, number>;
} | null>(null);

function GroupThreadItem() {
  const aui = useAui();
  const threadLoading = useThreadLoading();
  const currentThread = useAuiState((state) => state.threadListItem);
  const tree = useContext(ThreadTreeContext);
  const row = useContext(ThreadRowContext);
  const [isRenameOpen, setIsRenameOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [renameTitle, setRenameTitle] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  if (!tree || !row || !currentThread || currentThread.id !== row.thread.id)
    return null;

  const { thread, readOnly, pinned } = row;
  const { history, workspaces, threadWorkspaceIds, onSelectThread } = tree;
  const id = threadPreferenceId(thread);
  const workspaceId = threadWorkspaceIds.get(thread.id);
  const unread = history.preferences.unreadThreads.includes(id);
  const isRunning = Boolean(currentThread.isRunning ?? thread.isRunning);
  const threadTitle = thread.title ?? currentThread.title ?? "新对话";
  const folderName = readOnly
    ? "已归档"
    : (workspaces.get(workspaceId ?? "")?.name ?? "未分组");
  const timeDisplay = formatThreadTime(thread.lastMessageAt);
  const binding = selectionFromRemoteCustom(thread.custom);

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
      toast.add({ title: "无法重命名对话", type: "error" });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteConfirm = async () => {
    try {
      setIsDeleting(true);
      await aui.threads.item({ id: currentThread.id }).delete();
      history.forgetThread(id);
      setIsDeleteOpen(false);
    } catch {
      toast.add({ title: "无法永久删除对话", type: "error" });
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
                disabled={readOnly}
                aria-description={unread ? "未读" : undefined}
                render={<ThreadListItemPrimitive.Trigger />}
                onClickCapture={(event) => {
                  if (!readOnly) {
                    if (threadLoading) event.preventDefault();
                    history.markRead(id);
                    onSelectThread(workspaceId);
                    if (threadLoading) {
                      void threadLoading.selectThread(currentThread.id);
                    }
                  }
                }}
              />
            }
          >
            <span className="relative grid size-4 shrink-0 place-items-center">
              {isRunning ? (
                <ThreadItemLoader />
              ) : unread ? (
                <span
                  aria-hidden="true"
                  className="size-1.5 rounded-full bg-[var(--ds-background-information-bold)]"
                />
              ) : pinned ? (
                <MessageCircle aria-hidden="true" />
              ) : null}
              {unread && isRunning && (
                <span
                  aria-hidden="true"
                  className="absolute -top-0.5 -left-0.5 size-1.5 rounded-full bg-[var(--ds-background-information-bold)]"
                />
              )}
            </span>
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

        {!readOnly && (
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <SidebarMenuAction
                  showOnHover
                  disabled={!thread.remoteId}
                  aria-label="更多操作"
                >
                  <MoreHorizontal aria-hidden="true" />
                </SidebarMenuAction>
              }
            />
            <DropdownMenuContent side="right" align="start">
              <DropdownMenuItem onClick={() => history.toggleThreadPin(id)}>
                {pinned ? (
                  <PinOff aria-hidden="true" />
                ) : (
                  <Pin aria-hidden="true" />
                )}
                {pinned ? "取消置顶" : "置顶"}
              </DropdownMenuItem>
              <DropdownMenuItem disabled={isRunning} onClick={handleOpenRename}>
                <Pencil aria-hidden="true" />
                <span>重命名</span>
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => history.toggleUnread(id)}>
                {unread ? (
                  <MailOpen aria-hidden="true" />
                ) : (
                  <Mail aria-hidden="true" />
                )}
                {unread ? "标记已读" : "标记未读"}
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuSub>
                <DropdownMenuSubTrigger>
                  <FolderClosed aria-hidden="true" />
                  项目
                </DropdownMenuSubTrigger>
                <DropdownMenuSubContent>
                  {Array.from(workspaces.values(), (workspace) => (
                    <DropdownMenuItem
                      key={workspace.id}
                      disabled={workspace.id === workspaceId}
                      onClick={() => history.moveThread(id, workspace.id)}
                    >
                      <FolderClosed aria-hidden="true" />
                      <span className="truncate">{workspace.name}</span>
                    </DropdownMenuItem>
                  ))}
                  {workspaces.size > 0 && <DropdownMenuSeparator />}
                  <DropdownMenuItem
                    disabled={!workspaceId}
                    onClick={() => history.moveThread(id, null)}
                  >
                    <FolderOpen aria-hidden="true" />
                    移出项目
                  </DropdownMenuItem>
                </DropdownMenuSubContent>
              </DropdownMenuSub>
              <DropdownMenuItem
                disabled={!binding}
                onClick={() => {
                  if (!binding) return;
                  void openWorkspaceFolder(
                    binding.workspaceId,
                    binding.workspaceBindingVersion,
                  ).catch(() =>
                    toast.add({
                      title: "无法打开会话绑定的文件夹",
                      type: "error",
                    }),
                  );
                }}
              >
                <FolderOpen aria-hidden="true" />
                打开文件夹
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                disabled={isRunning}
                variant="destructive"
                onClick={() => setIsDeleteOpen(true)}
              >
                <Trash2 aria-hidden="true" />
                <span>永久删除</span>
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

        <AlertDialog
          open={isDeleteOpen}
          onOpenChange={(open) => {
            if (!isDeleting) setIsDeleteOpen(open);
          }}
        >
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>永久删除对话</AlertDialogTitle>
              <AlertDialogDescription>
                确定要永久删除“{threadTitle}”吗？删除后将无法恢复。
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel disabled={isDeleting}>取消</AlertDialogCancel>
              <Button
                variant="destructive"
                onClick={() => void handleDeleteConfirm()}
                disabled={isDeleting || isRunning}
              >
                {isDeleting ? "正在删除…" : "确认删除"}
              </Button>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </ThreadListItemPrimitive.Root>
    </SidebarMenuItem>
  );
}

const threadRowComponents = { ThreadListItem: GroupThreadItem };

function ThreadRows({
  threads,
  pinned = false,
  archived = false,
}: {
  readonly threads: readonly WorkspaceThreadItem[];
  readonly pinned?: boolean;
  readonly archived?: boolean;
}) {
  const tree = useContext(ThreadTreeContext);
  const indices = archived ? tree?.archivedIndices : tree?.threadIndices;
  if (threads.length === 0) return null;
  return (
    <SidebarMenu>
      {threads.map((thread) => {
        const index = indices?.get(thread.id);
        return index === undefined ? null : (
          <ThreadRowContext.Provider
            key={thread.id}
            value={{ thread, pinned, readOnly: archived }}
          >
            <ThreadListPrimitive.ItemByIndex
              index={index}
              archived={archived}
              components={threadRowComponents}
            />
          </ThreadRowContext.Provider>
        );
      })}
    </SidebarMenu>
  );
}

function WorkspaceGroup({
  onRenameWorkspace,
  onRemoveWorkspace,
  group,
  onToggle,
  onExpandMore,
  onNewWorkspaceChat,
  onTogglePin,
  pinned,
}: WorkspaceEditActions & {
  readonly group: WorkspaceThreadGroup;
  readonly onToggle: () => void;
  readonly onExpandMore: () => void;
  readonly onNewWorkspaceChat: WorkspaceThreadTreeProps["onNewWorkspaceChat"];
  readonly onTogglePin: (workspaceId: string) => void;
  readonly pinned: boolean;
}) {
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
          onNewWorkspaceChat={onNewWorkspaceChat}
          onTogglePin={onTogglePin}
          pinned={pinned}
        />
      </SidebarMenu>
      {group.expanded ? (
        <>
          {group.empty ? (
            <p className="px-8 py-1 text-xs text-muted-foreground">暂无聊天</p>
          ) : (
            <ThreadRows threads={group.visibleThreads} />
          )}
          {group.hiddenLoadedCount > 0 ? (
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton
                  type="button"
                  onClick={onExpandMore}
                  className="text-muted-foreground/75 hover:text-foreground/75 hover:bg-sidebar-accent/50"
                  tooltip="展开显示"
                >
                  <span aria-hidden="true" className="size-4 shrink-0 block" />
                  <span className="min-w-0 flex-1 truncate text-left">
                    展开显示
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

function HistorySection({
  section,
  expanded,
  toggle,
  children,
}: PropsWithChildren<{
  readonly section: SidebarSection;
  readonly expanded: boolean;
  readonly toggle: (section: SidebarSection) => void;
}>) {
  const labelId = useId();
  const contentId = useId();
  return (
    <SidebarGroup>
      <SidebarGroupLabel
        render={<button id={labelId} type="button" />}
        className="group/history-label h-7 w-full gap-1.5 text-left hover:bg-sidebar-accent group-data-[collapsible=icon]:hidden [&>svg]:size-3"
        aria-expanded={expanded}
        aria-controls={contentId}
        onClick={() => toggle(section)}
      >
        {section === "pinned" ? "置顶" : "项目"}
        <ChevronRight
          aria-hidden="true"
          className="group-aria-expanded/history-label:rotate-90"
        />
      </SidebarGroupLabel>
      <SidebarGroupContent
        id={contentId}
        role="region"
        aria-labelledby={labelId}
        hidden={!expanded}
        className="group-data-[collapsible=icon]:hidden"
      >
        {expanded ? <div className="grid gap-2">{children}</div> : null}
      </SidebarGroupContent>
    </SidebarGroup>
  );
}

export function WorkspaceThreadTree({
  onRenameWorkspace,
  onRemoveWorkspace,
  projection,
  onToggleWorkspace,
  onExpandMoreWorkspace,
  onSelectThread,
  onNewWorkspaceChat,
  history,
}: WorkspaceThreadTreeProps) {
  const threadIds = useAuiState((state) => state.threads.threadIds);
  const archivedIds = useAuiState((state) => state.threads.archivedThreadIds);
  const threadIndices = useMemo(
    () => new Map(threadIds.map((id, index) => [id, index])),
    [threadIds],
  );
  const archivedIndices = useMemo(
    () => new Map(archivedIds.map((id, index) => [id, index])),
    [archivedIds],
  );
  const workspaces = new Map<string, WorkspaceSummary>();
  const pinnedGroups: WorkspaceThreadGroup[] = [];
  const projectGroups: WorkspaceThreadGroup[] = [];
  for (const group of projection.activeGroups) {
    if (group.workspace) workspaces.set(group.workspace.id, group.workspace);
    if (
      group.workspace &&
      history.preferences.pinnedWorkspaces.includes(group.workspace.id)
    ) {
      pinnedGroups.push(group);
    } else {
      projectGroups.push(group);
    }
  }

  const renderGroup = (group: WorkspaceThreadGroup, pinned: boolean) => (
    <WorkspaceGroup
      onRenameWorkspace={onRenameWorkspace}
      onRemoveWorkspace={onRemoveWorkspace}
      key={group.key}
      group={group}
      onToggle={() => onToggleWorkspace(group)}
      onExpandMore={() => onExpandMoreWorkspace?.(group)}
      onNewWorkspaceChat={onNewWorkspaceChat}
      onTogglePin={history.toggleWorkspacePin}
      pinned={pinned}
    />
  );

  return (
    <ThreadListPrimitive.Root className="contents">
      <ThreadTreeContext.Provider
        value={{
          history,
          onSelectThread,
          workspaces,
          threadWorkspaceIds: projection.threadWorkspaceIds,
          threadIndices,
          archivedIndices,
        }}
      >
        <div data-testid="workspace-thread-tree">
          {(projection.pinnedThreads.length > 0 || pinnedGroups.length > 0) && (
            <HistorySection
              section="pinned"
              expanded={!history.preferences.collapsed.includes("pinned")}
              toggle={history.toggleSection}
            >
              <ThreadRows threads={projection.pinnedThreads} pinned />
              {pinnedGroups.map((group) => renderGroup(group, true))}
            </HistorySection>
          )}
          <HistorySection
            section="projects"
            expanded={!history.preferences.collapsed.includes("projects")}
            toggle={history.toggleSection}
          >
            {projectGroups.map((group) => renderGroup(group, false))}
            {projection.archivedThreads.length > 0 && (
              <section aria-label="已归档" data-workspace-group="archived">
                <SidebarMenu>
                  <SidebarMenuItem>
                    <SidebarMenuButton disabled tooltip="已归档">
                      <FolderClosed aria-hidden="true" />
                      <span>已归档</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                </SidebarMenu>
                <ThreadRows threads={projection.archivedThreads} archived />
              </section>
            )}
          </HistorySection>
        </div>
      </ThreadTreeContext.Provider>
    </ThreadListPrimitive.Root>
  );
}
