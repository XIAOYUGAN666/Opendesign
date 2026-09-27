"use client";

import { useEffect, useState } from "react";
import { ChevronDown, X } from "lucide-react";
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
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import type { useSkillCatalog } from "@/hooks/use-skill-catalog";
import type {
  PendingSkillImportV1,
  SkillCatalogEntryV1,
  SkillFilePreviewV1,
} from "@/lib/skills/generated/host-contract";
import { SkillFileTree } from "./skill-file-tree";
import { SkillFilePreview } from "./skill-file-preview";

type Catalog = ReturnType<typeof useSkillCatalog>;
type Action = "install" | "trust" | "uninstall";
function message(error: unknown): string {
  const category =
    typeof error === "object" && error !== null && "category" in error
      ? String((error as { category: unknown }).category)
      : "unavailable";
  return (
    (
      {
        revisionConflict: "状态已变化，请刷新后重试。",
        agentUnavailable: "Agent 尚未连接，安装状态已保留。",
        digestMismatch: "技能文件校验失败。",
        trustRequired: "需要先确认信任本机导入。",
      } as Record<string, string>
    )[category] ?? `操作失败：${category}`
  );
}

export function SkillDetailDialog({
  entry,
  pending,
  catalog,
  onClose,
}: {
  readonly entry: SkillCatalogEntryV1;
  readonly pending?: PendingSkillImportV1;
  readonly catalog: Catalog;
  readonly onClose: () => void;
}) {
  const [selected, setSelected] = useState(
    entry.files.find((file) => file.displayName === "SKILL.md")?.id ??
      entry.files[0]?.id,
  );
  const [fileLoad, setFileLoad] = useState<{
    key: string;
    preview?: SkillFilePreviewV1;
    error?: string;
  }>();
  const [notice, setNotice] = useState<string>();
  const [confirm, setConfirm] = useState<Action>();
  const projected = catalog.entries.find(
    (item) => item.id === entry.id && item.digest === entry.digest,
  );
  const installed = entry.installState === "installed";
  const removable = installed || entry.installState === "repairRequired";
  const synced = projected?.synced ?? false;
  const enabled = projected?.enabled ?? false;
  const fileKey = `${entry.id}:${entry.digest}:${pending?.token ?? ""}:${selected ?? ""}`;
  const preview = fileLoad?.key === fileKey ? fileLoad.preview : undefined;
  const fileError = fileLoad?.key === fileKey ? fileLoad.error : undefined;

  useEffect(() => {
    let active = true;
    if (!selected) return;
    catalog.actions
      .readFile(entry.id, selected, pending?.token)
      .then((value) => {
        if (active) setFileLoad({ key: fileKey, preview: value });
      })
      .catch((error) => {
        if (active) setFileLoad({ key: fileKey, error: message(error) });
      });
    return () => {
      active = false;
    };
    // The file reader is a stable Host adapter; entry identity and opaque file ID govern reload.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entry.id, entry.digest, fileKey, selected, pending?.token]);

  const perform = async (action: Action) => {
    try {
      if (action === "install")
        await catalog.actions.install(entry, pending?.token);
      if (action === "trust") await catalog.actions.trust(entry);
      if (action === "uninstall") await catalog.actions.uninstall(entry);
      setNotice(
        action === "install"
          ? "已安装。请等待 Agent 同步，再手动启用。"
          : action === "uninstall"
            ? "已请求卸载。"
            : "已确认信任本机技能。",
      );
      if (pending && action === "install") catalog.actions.clearPendingImport();
    } catch (error) {
      setNotice(message(error));
    }
  };

  return (
    <>
      <Dialog
        open
        onOpenChange={(open) => {
          if (!open) onClose();
        }}
      >
        <DialogContent
          showCloseButton={false}
          className="flex h-[min(90vh,62rem)] w-[min(92vw,100rem)] max-w-none flex-col gap-0 overflow-hidden p-0 sm:max-w-none"
        >
          <header className="flex shrink-0 flex-col gap-3 border-b px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <DialogTitle className="truncate text-lg">
                {entry.name}
              </DialogTitle>
              <DialogDescription className="line-clamp-1">
                {entry.description}
              </DialogDescription>
            </div>
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
              {entry.installState === "available" ? (
                <Button
                  disabled={catalog.busy}
                  onClick={() => setConfirm("install")}
                >
                  安装
                </Button>
              ) : null}
              {installed &&
              entry.source === "local" &&
              entry.trustState === "unconfirmed" ? (
                <Button
                  disabled={catalog.busy}
                  onClick={() => setConfirm("trust")}
                >
                  确认信任
                </Button>
              ) : null}
              {installed ? (
                <label className="flex items-center gap-2 text-sm">
                  <span>{enabled ? "已启用" : "未启用"}</span>
                  <Switch
                    aria-label="启用技能"
                    checked={enabled}
                    disabled={
                      !synced ||
                      catalog.busy ||
                      entry.trustState === "unconfirmed"
                    }
                    onCheckedChange={(checked) =>
                      void catalog.actions
                        .activate(entry, checked)
                        .catch((error) => setNotice(message(error)))
                    }
                  />
                </label>
              ) : null}
              {removable ? (
                <Button
                  disabled={catalog.busy}
                  onClick={() => setConfirm("uninstall")}
                  variant="outline"
                >
                  卸载
                </Button>
              ) : null}
              <DialogClose
                aria-label="关闭详情"
                render={<Button size="icon-sm" variant="outline" />}
              >
                <X aria-hidden="true" />
              </DialogClose>
            </div>
          </header>
          {notice ? (
            <p className="border-b px-6 py-2 text-sm" role="status">
              {notice}
            </p>
          ) : null}
          <div className="grid min-h-0 flex-1 grid-cols-1 overflow-y-auto md:grid-cols-[minmax(15rem,22%)_minmax(0,1fr)] md:overflow-hidden">
            <aside className="space-y-4 border-b p-5 md:overflow-y-auto md:border-r md:border-b-0">
              <Collapsible defaultOpen>
                <CollapsibleTrigger className="flex w-full items-center justify-between text-sm font-medium">
                  关于 <ChevronDown aria-hidden="true" className="size-4" />
                </CollapsibleTrigger>
                <CollapsibleContent className="pt-3 text-sm text-muted-foreground">
                  <p className="max-h-36 overflow-y-auto">
                    {entry.description}
                  </p>
                  <dl className="mt-4 space-y-2 break-all">
                    <div>
                      <dt>来源</dt>
                      <dd>
                        {entry.source === "bundled" ? "随应用内置" : "本机导入"}
                      </dd>
                    </div>
                    <div>
                      <dt>摘要</dt>
                      <dd className="font-mono text-xs">{entry.digest}</dd>
                    </div>
                    <div>
                      <dt>状态</dt>
                      <dd>
                        {entry.installState === "available"
                          ? "未安装"
                          : entry.installState === "installed"
                            ? "已安装"
                            : entry.installState === "pendingUninstall"
                              ? "等待 Agent 确认卸载"
                              : "需要修复"}
                      </dd>
                    </div>
                  </dl>
                </CollapsibleContent>
              </Collapsible>
              <Collapsible defaultOpen>
                <CollapsibleTrigger className="flex w-full items-center justify-between border-t pt-4 text-sm font-medium">
                  文件 <ChevronDown aria-hidden="true" className="size-4" />
                </CollapsibleTrigger>
                <CollapsibleContent className="pt-2">
                  <SkillFileTree
                    files={entry.files}
                    selected={selected}
                    onSelect={setSelected}
                  />
                </CollapsibleContent>
              </Collapsible>
            </aside>
            <section
              aria-label="技能文件预览"
              className="min-w-0 p-6 md:overflow-y-auto md:p-8"
            >
              <p className="mb-5 border-b pb-3 text-sm text-muted-foreground">
                {entry.files.find((file) => file.id === selected)
                  ?.displayName ?? "选择文件"}
              </p>
              {fileError ? (
                <p role="alert">{fileError}</p>
              ) : preview ? (
                <SkillFilePreview preview={preview} />
              ) : (
                <p role="status">正在读取文件…</p>
              )}
            </section>
          </div>
        </DialogContent>
      </Dialog>
      <AlertDialog
        open={confirm !== undefined}
        onOpenChange={(open) => {
          if (!open) setConfirm(undefined);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {confirm === "uninstall"
                ? "卸载技能？"
                : confirm === "trust"
                  ? "信任本机技能？"
                  : "安装技能？"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirm === "trust"
                ? "请确认已审查技能文件及摘要。信任后该技能才可启用。"
                : confirm === "uninstall"
                  ? "将停用该技能并等待 Agent 确认，再清理安装副本。"
                  : "安装后仍需手动启用。"}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (confirm) void perform(confirm);
                setConfirm(undefined);
              }}
            >
              确认
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
