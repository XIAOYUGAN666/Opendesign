"use client";

import { Button } from "@/components/ui/button";

export type WorkspaceRecoveryKind =
  "catalog" | "execution" | "workspace" | "binding" | "recovery";

export type WorkspaceRecoveryActionProps = {
  readonly kind: WorkspaceRecoveryKind;
  readonly compact?: boolean | undefined;
  readonly onRetryCatalog?: (() => void) | undefined;
  readonly onRetryExecution?: (() => void) | undefined;
  readonly onRelink?: (() => void) | undefined;
  readonly onReloadWorkspace?: (() => void) | undefined;
};

const COPY: Readonly<
  Record<WorkspaceRecoveryKind, { message: string; action?: string }>
> = {
  catalog: { message: "暂时无法读取项目。", action: "重试" },
  execution: { message: "暂时无法检查项目是否可以执行。", action: "重试" },
  workspace: { message: "暂时无法访问项目文件夹。", action: "重新关联文件夹" },
  binding: {
    message: "项目绑定已变化，请刷新项目后重新选择。",
    action: "刷新项目",
  },
  recovery: { message: "当前连接需要恢复后才能继续。" },
};

export function WorkspaceRecoveryAction({
  kind,
  compact = false,
  onRetryCatalog,
  onRetryExecution,
  onRelink,
  onReloadWorkspace,
}: WorkspaceRecoveryActionProps) {
  const copy = COPY[kind];
  const action =
    kind === "catalog"
      ? onRetryCatalog
      : kind === "execution"
        ? onRetryExecution
        : kind === "workspace"
          ? onRelink
          : kind === "binding"
            ? onReloadWorkspace
            : undefined;

  if (compact) {
    return action && copy.action ? (
      <Button type="button" size="sm" variant="outline" onClick={action}>
        {copy.action}
      </Button>
    ) : null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span role="status">{copy.message}</span>
      {action && copy.action ? (
        <Button type="button" size="sm" variant="outline" onClick={action}>
          {copy.action}
        </Button>
      ) : null}
    </div>
  );
}
