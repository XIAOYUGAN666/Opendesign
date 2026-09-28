"use client";

import { Button } from "@/components/ui/button";

export type WorkspaceRecoveryKind =
  "api" | "agent" | "workspace" | "binding" | "recovery";

export type WorkspaceRecoveryActionProps = {
  readonly kind: WorkspaceRecoveryKind;
  readonly compact?: boolean | undefined;
  readonly onRetryApi?: (() => void) | undefined;
  readonly onRetryAgent?: (() => void) | undefined;
  readonly onRelink?: (() => void) | undefined;
  readonly onReloadWorkspace?: (() => void) | undefined;
};

const COPY: Readonly<
  Record<WorkspaceRecoveryKind, { message: string; action?: string }>
> = {
  api: { message: "项目服务暂时不可用。", action: "重试项目服务" },
  agent: { message: "Agent Server 暂时不可用。", action: "重试 Agent Server" },
  workspace: { message: "项目项目不可用。", action: "重新关联文件夹" },
  binding: {
    message: "项目绑定已变化，请刷新项目后重新选择。",
    action: "刷新项目",
  },
  recovery: { message: "当前连接需要恢复后才能继续。" },
};

export function WorkspaceRecoveryAction({
  kind,
  compact = false,
  onRetryApi,
  onRetryAgent,
  onRelink,
  onReloadWorkspace,
}: WorkspaceRecoveryActionProps) {
  const copy = COPY[kind];
  const action =
    kind === "api"
      ? onRetryApi
      : kind === "agent"
        ? onRetryAgent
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
