"use client";

import { useRef, useState } from "react";
import {
  Clock,
  FolderClosed,
  FolderOpen,
  MoreHorizontal,
  Pencil,
  Pin,
  PinOff,
  SquarePen,
  Trash2,
} from "lucide-react";
import type { WorkspaceThreadGroup } from "@/features/workspaces/workspace-thread-projection";
import {
  getWorkspaceDisplay,
  openWorkspaceFolder,
} from "@/features/workspaces/desktop-client";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";
import { toast } from "@/components/ui/toast";
import {
  SidebarMenuItem,
  SidebarMenuButton,
  SidebarMenuAction,
} from "@/components/ui/sidebar";
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
} from "@/components/ui/tooltip";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogCancel,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SidebarTitle } from "@/features/chat/components/sidebar-title";

export type WorkspaceEditActions = {
  readonly onRenameWorkspace?: (id: string, name: string) => Promise<unknown>;
  readonly onRemoveWorkspace?: (id: string) => Promise<unknown>;
};

function createdAtLabel(value: string | null) {
  if (!value || Number.isNaN(Date.parse(value))) return "创建时间未知";
  const date = new Date(value);
  return `创建于 ${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日 ${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}

export function WorkspaceGroupHeader({
  group,
  onToggle,
  onRenameWorkspace,
  onRemoveWorkspace,
  onNewWorkspaceChat,
  onTogglePin,
  pinned,
}: WorkspaceEditActions & {
  readonly group: WorkspaceThreadGroup;
  readonly onToggle: () => void;
  readonly onNewWorkspaceChat: (workspace: WorkspaceSummary) => void;
  readonly onTogglePin: (workspaceId: string) => void;
  readonly pinned: boolean;
}) {
  const workspace = group.workspace;
  const [menuOpen, setMenuOpen] = useState(false);
  const [hoverOpen, setHoverOpen] = useState(false);
  const [dialog, setDialog] = useState<"rename" | "remove" | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [path, setPath] = useState("正在读取路径…");
  const request = useRef(0);
  const canToggle = !group.readOnly;

  async function loadPath() {
    if (!workspace) return;
    const generation = ++request.current;
    setPath("正在读取路径…");
    try {
      const display = await getWorkspaceDisplay(workspace.id);
      if (generation !== request.current) return;
      setPath(
        display.workspaceBindingVersion ===
          workspace.primaryWorkspace.bindingVersion
          ? display.displayPath
          : "路径已变化，请重新打开",
      );
    } catch {
      if (generation === request.current) setPath("路径暂不可用");
    }
  }

  function openDialog(next: "rename" | "remove") {
    setError(undefined);
    setName(workspace?.name ?? "");
    setHoverOpen(false);
    setDialog(next);
  }

  async function submit() {
    if (!workspace || busy) return;
    const trimmed = name.trim();
    if (dialog === "rename" && (!trimmed || Array.from(trimmed).length > 120)) {
      setError("项目名称应为 1–120 个字符。");
      return;
    }
    setBusy(true);
    setError(undefined);
    try {
      if (dialog === "rename") {
        if (!onRenameWorkspace) throw new Error("unavailable");
        await onRenameWorkspace(workspace.id, trimmed);
      } else {
        if (!onRemoveWorkspace) throw new Error("unavailable");
        await onRemoveWorkspace(workspace.id);
      }
      setDialog(null);
    } catch {
      setError("操作失败，请检查连接后重试。");
    } finally {
      setBusy(false);
    }
  }

  return (
    <SidebarMenuItem>
      <Tooltip
        open={hoverOpen && !menuOpen && dialog === null}
        onOpenChange={(open) => {
          setHoverOpen(open);
          if (open && !menuOpen && dialog === null) void loadPath();
        }}
      >
        <TooltipTrigger
          render={
            <SidebarMenuButton
              type="button"
              disabled={!canToggle}
              aria-expanded={canToggle ? group.expanded : undefined}
              onClick={canToggle ? onToggle : undefined}
              className={
                workspace
                  ? "group-has-data-[sidebar=menu-action]/menu-item:pr-14"
                  : undefined
              }
            />
          }
        >
          {group.expanded ? (
            <FolderOpen aria-hidden="true" />
          ) : (
            <FolderClosed aria-hidden="true" />
          )}
          <SidebarTitle>{group.label}</SidebarTitle>
        </TooltipTrigger>
        {workspace && (
          <TooltipContent
            side="right"
            align="center"
            sideOffset={8}
            className="z-50 flex max-w-xs flex-col items-start gap-1.5 rounded-lg border border-border bg-popover p-2.5 text-xs text-popover-foreground shadow-md"
            arrowClassName="bg-popover fill-popover border-l border-b border-border"
          >
            <div className="line-clamp-2 font-medium leading-snug">
              {workspace.name}
            </div>
            <div className="flex items-start gap-1.5 text-muted-foreground">
              <FolderClosed className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="min-w-0 break-all">{path}</span>
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <Clock className="size-3.5 shrink-0" aria-hidden="true" />
              <span>{createdAtLabel(workspace.createdAt)}</span>
            </div>
          </TooltipContent>
        )}
      </Tooltip>
      {workspace && !group.readOnly && (
        <Tooltip>
          <TooltipTrigger
            render={
              <SidebarMenuAction
                className="right-7"
                aria-label={`在${workspace.name}中新对话`}
                onClick={() => onNewWorkspaceChat(workspace)}
              />
            }
          >
            <SquarePen aria-hidden="true" />
          </TooltipTrigger>
          <TooltipContent side="right">新对话</TooltipContent>
        </Tooltip>
      )}
      {workspace && !group.readOnly && (
        <DropdownMenu
          open={menuOpen}
          onOpenChange={(open) => {
            setMenuOpen(open);
            if (open) setHoverOpen(false);
          }}
        >
          <DropdownMenuTrigger
            render={
              <SidebarMenuAction
                showOnHover
                aria-label={`${workspace.name}的更多操作`}
              >
                <MoreHorizontal aria-hidden="true" />
              </SidebarMenuAction>
            }
          />
          <DropdownMenuContent side="right" align="start">
            <DropdownMenuItem onClick={() => onTogglePin(workspace.id)}>
              {pinned ? (
                <PinOff aria-hidden="true" />
              ) : (
                <Pin aria-hidden="true" />
              )}
              {pinned ? "取消置顶" : "置顶"}
            </DropdownMenuItem>
            <DropdownMenuItem
              onClick={() => {
                void openWorkspaceFolder(
                  workspace.id,
                  workspace.primaryWorkspace.bindingVersion,
                ).catch(() =>
                  toast.add({ title: "无法打开项目文件夹", type: "error" }),
                );
              }}
            >
              <FolderOpen aria-hidden="true" />
              打开文件夹
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={!onRenameWorkspace}
              onClick={() => openDialog("rename")}
            >
              <Pencil aria-hidden="true" />
              重命名
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={!onRemoveWorkspace}
              variant="destructive"
              onClick={() => openDialog("remove")}
            >
              <Trash2 aria-hidden="true" />
              删除项目
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      )}
      <Dialog
        open={dialog === "rename"}
        onOpenChange={(open) => {
          if (!open && !busy) setDialog(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>重命名项目</DialogTitle>
            <DialogDescription>请输入新的项目名称。</DialogDescription>
          </DialogHeader>
          <form
            className="grid gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <Input
              aria-label="项目名称"
              value={name}
              onChange={(event) => setName(event.target.value)}
              autoFocus
              disabled={busy}
            />
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setDialog(null)}
              >
                取消
              </Button>
              <Button
                type="submit"
                disabled={
                  busy || !name.trim() || Array.from(name.trim()).length > 120
                }
              >
                {busy ? "正在保存…" : "保存"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
      <AlertDialog
        open={dialog === "remove"}
        onOpenChange={(open) => {
          if (!open && !busy) setDialog(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>删除项目</AlertDialogTitle>
            <AlertDialogDescription>
              将“{workspace?.name}
              ”从项目列表中移除。文件夹与会话记录会保留，分在此项目下的会话将归入“未分组”。
            </AlertDialogDescription>
          </AlertDialogHeader>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={busy}>取消</AlertDialogCancel>
            <Button
              variant="destructive"
              disabled={busy}
              onClick={() => void submit()}
            >
              {busy ? "正在删除…" : "删除项目"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </SidebarMenuItem>
  );
}
