"use client";

import { Button } from "@/components/ui/button";

export type ProjectRecoveryKind =
  "api" | "agent" | "project" | "binding" | "recovery" | "e2b";

export type ProjectRecoveryActionProps = {
  readonly kind: ProjectRecoveryKind;
  readonly compact?: boolean | undefined;
  readonly onRetryApi?: (() => void) | undefined;
  readonly onRetryAgent?: (() => void) | undefined;
  readonly onRelink?: (() => void) | undefined;
  readonly onReloadProject?: (() => void) | undefined;
};

const COPY: Readonly<
  Record<ProjectRecoveryKind, { message: string; action?: string }>
> = {
  api: { message: "项目服务暂时不可用。", action: "重试项目服务" },
  agent: { message: "Agent Server 暂时不可用。", action: "重试 Agent Server" },
  project: { message: "项目工作区不可用。", action: "重新关联文件夹" },
  binding: {
    message: "工作区绑定已变化，请刷新项目后重新选择。",
    action: "刷新项目",
  },
  recovery: { message: "当前连接需要恢复后才能继续。" },
  e2b: { message: "当前执行环境尚未接通，暂不能发送。" },
};

export function ProjectRecoveryAction({
  kind,
  compact = false,
  onRetryApi,
  onRetryAgent,
  onRelink,
  onReloadProject,
}: ProjectRecoveryActionProps) {
  const copy = COPY[kind];
  const action =
    kind === "api"
      ? onRetryApi
      : kind === "agent"
        ? onRetryAgent
        : kind === "project"
          ? onRelink
          : kind === "binding"
            ? onReloadProject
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
