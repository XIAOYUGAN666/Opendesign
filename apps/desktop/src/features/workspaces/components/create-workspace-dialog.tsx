"use client";

import { useState, type FormEvent } from "react";
import { Folder, FolderPlus, X } from "lucide-react";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  pickWorkspaceFolder,
  type WorkspaceFolderSelection,
} from "@/features/workspaces/desktop-client";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";

export type CreateWorkspaceDialogProps = {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly onCreateManaged: (request: {
    name: string;
  }) => Promise<WorkspaceSummary>;
  readonly onCreateLinked: (request: {
    folderIntentId: string;
  }) => Promise<WorkspaceSummary>;
  readonly workspaceToRelink?: WorkspaceSummary | null;
  readonly onRelink?: (request: {
    workspaceId: string;
    folderIntentId: string;
  }) => Promise<WorkspaceSummary>;
  readonly onCreated: (workspace: WorkspaceSummary) => void;
  readonly onExistingWorkspaceId?:
    ((workspaceId: string) => void | Promise<void>) | undefined;
  readonly pickFolder?: () => Promise<WorkspaceFolderSelection>;
};

function errorMessage(error: unknown): string {
  if (
    error &&
    typeof error === "object" &&
    "existingWorkspaceId" in error &&
    (error as { existingWorkspaceId?: unknown }).existingWorkspaceId
  ) {
    return "此文件夹已关联一个项目，现有项目会保留。";
  }
  return "项目创建失败，请检查连接后重试。";
}

export function CreateWorkspaceDialog({
  open,
  onOpenChange,
  onCreateManaged,
  onCreateLinked,
  workspaceToRelink = null,
  onRelink,
  onCreated,
  onExistingWorkspaceId,
  pickFolder = pickWorkspaceFolder,
}: CreateWorkspaceDialogProps) {
  const [name, setName] = useState("");
  const [selectedFolder, setSelectedFolder] =
    useState<
      Extract<WorkspaceFolderSelection, { outcome: "selected" }>["intent"]
    >();
  const [error, setError] = useState<string>();
  const [submitting, setSubmitting] = useState(false);
  const [selectingFolder, setSelectingFolder] = useState(false);
  const isRelinking = workspaceToRelink !== null;

  function handleOpenChange(nextOpen: boolean) {
    if (!nextOpen && selectingFolder) return;
    if (!nextOpen) {
      setName("");
      setError(undefined);
      setSelectedFolder(undefined);
      setSubmitting(false);
      setSelectingFolder(false);
    }
    onOpenChange(nextOpen);
  }

  async function selectFolder() {
    if (submitting || selectingFolder) return;
    setError(undefined);
    setSelectingFolder(true);
    try {
      const picked = await pickFolder();
      if (picked.outcome === "selected") {
        setSelectedFolder(picked.intent);
      }
    } catch {
      setError("无法打开本地文件夹选择器，请重试。");
    } finally {
      setSelectingFolder(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const trimmedName = name.trim();
    if (!isRelinking && !selectedFolder && !trimmedName) {
      setError("请输入项目名称。");
      return;
    }
    if (
      !isRelinking &&
      !selectedFolder &&
      Array.from(trimmedName).length > 120
    ) {
      setError("项目名称不能超过 120 个字符。");
      return;
    }
    if (isRelinking && !selectedFolder) {
      setError("请选择一个本地文件夹。");
      return;
    }

    setError(undefined);
    setSubmitting(true);
    try {
      let workspace: WorkspaceSummary;
      if (isRelinking) {
        if (!onRelink || !selectedFolder) {
          throw new Error("Relink is unavailable");
        }
        workspace = await onRelink({
          workspaceId: workspaceToRelink.id,
          folderIntentId: selectedFolder.id,
        });
      } else if (selectedFolder) {
        workspace = await onCreateLinked({
          folderIntentId: selectedFolder.id,
        });
      } else {
        workspace = await onCreateManaged({ name: trimmedName });
      }
      onCreated(workspace);
      handleOpenChange(false);
    } catch (caught) {
      const existingWorkspaceId =
        caught &&
        typeof caught === "object" &&
        "existingWorkspaceId" in caught &&
        (caught as { existingWorkspaceId?: unknown }).existingWorkspaceId;
      if (typeof existingWorkspaceId === "string" && onExistingWorkspaceId) {
        try {
          await onExistingWorkspaceId(existingWorkspaceId);
          handleOpenChange(false);
        } catch {
          setError("项目恢复失败，请检查连接后重试。");
        }
        return;
      }
      const existingWorkspace =
        caught &&
        typeof caught === "object" &&
        "existingWorkspace" in caught &&
        (caught as { existingWorkspace?: unknown }).existingWorkspace;
      if (existingWorkspace && typeof existingWorkspace === "object") {
        onCreated(existingWorkspace as WorkspaceSummary);
        handleOpenChange(false);
      } else {
        setError(errorMessage(caught));
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="gap-5 p-5 sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {isRelinking ? "重新关联文件夹" : "创建项目"}
          </DialogTitle>
          <DialogDescription className="sr-only">
            {isRelinking
              ? "为当前项目选择一个新的本地文件夹。"
              : "输入项目名称可在默认位置创建项目；也可以选择一个本地文件夹。"}
          </DialogDescription>
        </DialogHeader>
        <form className="grid gap-5" onSubmit={submit}>
          {isRelinking ? (
            <p className="text-sm text-muted-foreground">
              {workspaceToRelink.name}
            </p>
          ) : selectedFolder ? null : (
            <label className="grid gap-2" htmlFor="workspace-name">
              <span className="sr-only">项目名称</span>
              <span className="flex h-10 items-center rounded-xl border border-input bg-background px-3 focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50">
                <Folder
                  aria-hidden="true"
                  className="size-4 shrink-0 text-muted-foreground"
                />
                <Input
                  id="workspace-name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  autoFocus
                  placeholder="项目名称"
                  disabled={submitting || selectingFolder}
                  className="h-full border-0 bg-transparent px-2 shadow-none focus-visible:border-0 focus-visible:ring-0"
                />
              </span>
            </label>
          )}
          <section className="grid gap-2" aria-label="源文件夹">
            <span className="text-sm font-medium">源文件夹</span>
            {selectedFolder ? (
              <div className="flex min-h-16 items-center gap-3 rounded-xl border border-border bg-muted/30 px-3">
                <Folder
                  aria-hidden="true"
                  className="size-4 shrink-0 text-muted-foreground"
                />
                <span className="min-w-0 flex-1 truncate text-sm">
                  {selectedFolder.displayName}
                </span>
                <Button
                  aria-label={`移除 ${selectedFolder.displayName}`}
                  className="shrink-0"
                  disabled={submitting || selectingFolder}
                  onClick={() => setSelectedFolder(undefined)}
                  size="icon-sm"
                  type="button"
                  variant="ghost"
                >
                  <X aria-hidden="true" />
                </Button>
              </div>
            ) : (
              <Button
                aria-label="选择本地文件夹"
                className="min-h-24 w-full flex-col gap-2 rounded-xl border-dashed text-muted-foreground hover:text-foreground"
                disabled={submitting || selectingFolder}
                onClick={() => void selectFolder()}
                type="button"
                variant="outline"
              >
                <FolderPlus aria-hidden="true" className="size-5" />
                <span>
                  {selectingFolder
                    ? "正在打开文件夹选择器…"
                    : "添加 OpenDesign 可读取和编辑的文件夹"}
                </span>
              </Button>
            )}
          </section>
          {!isRelinking ? (
            <details className="text-sm text-muted-foreground">
              <summary className="cursor-pointer select-none text-foreground">
                同步规则
              </summary>
              <p className="mt-2 leading-6">
                同步常规文件；忽略
                .env、密钥、.git、依赖目录和构建产物。单个文件最多 32
                MiB，全部文件最多 512 MiB。
              </p>
            </details>
          ) : null}
          {error ? (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : null}
          <div className="flex justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="ghost"
              disabled={submitting || selectingFolder}
              onClick={() => handleOpenChange(false)}
            >
              取消
            </Button>
            <Button type="submit" disabled={submitting || selectingFolder}>
              {submitting
                ? isRelinking
                  ? "正在关联…"
                  : "正在创建…"
                : isRelinking
                  ? "重新关联文件夹"
                  : "创建项目"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
