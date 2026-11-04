"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import {
  Progress,
  ProgressLabel,
  ProgressValue,
} from "@/components/ui/progress";
import { Spinner } from "@/components/ui/spinner";
import type {
  PluginOperationStageV2,
  PluginOperationV3,
} from "@/lib/plugins/generated/host-contract.v3";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";

const stageLabels: Record<PluginOperationStageV2, string> = {
  queued: "准备安装",
  validating: "校验插件和软件版本",
  downloading: "下载插件包",
  extracting: "解压插件包",
  verifying: "校验安装内容",
  publishing: "发布受管理插件",
  activating: "安装软件内组件",
  reconciling: "刷新插件状态",
  removing: "移除插件",
  purging: "清理插件数据",
  completed: "安装完成",
};

function formatBytes(value: number | null | undefined) {
  if (value == null) return "—";
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB"];
  let amount = value;
  let unit = units[0];
  for (const next of units) {
    amount /= 1024;
    unit = next;
    if (amount < 1024 || next === units.at(-1)) break;
  }
  return `${amount.toFixed(amount >= 10 ? 0 : 1)} ${unit}`;
}

export function PluginOperationProgress({
  operation,
  onCancel,
  onRetry,
  retryDisabled = false,
}: {
  readonly operation?: PluginOperationV3;
  readonly onCancel?: (operationId: string) => Promise<unknown>;
  readonly onRetry?: (operationId: string) => Promise<unknown>;
  readonly retryDisabled?: boolean;
}) {
  const [dismissedOperation, setDismissedOperation] = useState<string>();
  if (!operation) return null;
  const notificationKey = `${operation.operationId}:${operation.revision}`;
  if (dismissedOperation === notificationKey) return null;

  const actionLabel = {
    install: "安装",
    update: "更新",
    uninstall: "卸载",
    purge: "清理",
  }[operation.kind];
  const installing =
    operation.kind === "install" || operation.kind === "update";
  if (operation.state === "succeeded") {
    if (installing) return null;
    return (
      <p
        aria-live="polite"
        className="text-body text-muted-foreground"
        role="status"
      >
        {actionLabel}完成。
        {installing && operation.packageId === "rhino"
          ? "如需加载 Rhino 内插件，请手动重新启动 Rhino。"
          : null}
      </p>
    );
  }
  if (operation.state === "failed") {
    const rhinoYakResultUnknown =
      installing &&
      operation.packageId === "rhino" &&
      operation.stage === "activating" &&
      operation.error === "invalidContract";
    return (
      <Alert variant="destructive">
        <AlertTitle>
          {rhinoYakResultUnknown
            ? `${actionLabel}结果待确认`
            : `${actionLabel}未完成`}
        </AlertTitle>
        <AlertDescription>
          {rhinoYakResultUnknown
            ? "Rhino 安装器已执行，但管理器未能确认安装结果。请刷新 Rhino 状态；若仍未安装，请更新 OpenDesign 后重试。"
            : pluginOperationMessage(operation.error ?? "resultUnknown")}
        </AlertDescription>
        {operation.kind === "update" ? (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setDismissedOperation(notificationKey)}
          >
            关闭更新提示
          </Button>
        ) : null}
        {operation.kind === "uninstall" &&
        (operation.error === "pluginBusy" ||
          operation.error === "storageUnavailable") &&
        onRetry ? (
          <Button
            variant="outline"
            disabled={retryDisabled}
            onClick={() => void onRetry(operation.operationId)}
          >
            {operation.error === "storageUnavailable"
              ? "复核本次卸载"
              : "重试本次卸载"}
          </Button>
        ) : null}
      </Alert>
    );
  }
  if (operation.state === "cancelled") {
    return (
      <Alert>
        <AlertTitle>{actionLabel}已取消</AlertTitle>
        <AlertDescription>可以重新点击安装或更新。</AlertDescription>
      </Alert>
    );
  }

  const total = operation.bytesTotal;
  const completed = Math.min(
    operation.bytesCompleted ?? 0,
    total ?? Number.MAX_SAFE_INTEGER,
  );
  const determinate =
    operation.stage === "downloading" && total != null && total > 0;
  const percentage = determinate
    ? Math.min(100, Math.round((completed / total) * 100))
    : undefined;
  const cancelling = operation.cancelRequested;

  return (
    <section
      aria-label={`插件${actionLabel}进度`}
      aria-live="polite"
      className="flex flex-col gap-3 rounded-[var(--ds-radius-medium)] border p-3"
      role="region"
    >
      <div className="flex items-center gap-2">
        <Badge variant="secondary">{stageLabels[operation.stage]}</Badge>
        {operation.state === "queued" ? null : (
          <Spinner aria-label={`${actionLabel}进行中`} />
        )}
        <span className="text-body text-muted-foreground">
          {cancelling ? "正在取消…" : stageLabels[operation.stage]}
        </span>
        {onCancel && operation.canCancel ? (
          <Button
            className="ml-auto"
            disabled={cancelling}
            onClick={() => void onCancel(operation.operationId)}
            size="sm"
            variant="outline"
          >
            取消
          </Button>
        ) : null}
      </div>
      <Progress value={percentage ?? null}>
        <ProgressLabel>{determinate ? "下载进度" : "处理进度"}</ProgressLabel>
        {determinate ? <ProgressValue /> : null}
      </Progress>
      {determinate ? (
        <p className="text-body-small text-muted-foreground">
          {formatBytes(completed)} / {formatBytes(total)}
        </p>
      ) : null}
    </section>
  );
}
