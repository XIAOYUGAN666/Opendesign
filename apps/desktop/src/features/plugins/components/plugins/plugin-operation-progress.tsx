"use client";

import { useState, type ReactNode } from "react";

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
} from "@/features/plugins/view-types";
import { pluginOperationMessage } from "@/features/plugins/plugin-error-guidance";
import { useInstallationProgress } from "@/features/plugins/components/use-installation-progress";

const stageLabels: Record<PluginOperationStageV2, string> = {
  queued: "准备安装",
  validating: "校验插件和软件版本",
  downloading: "下载插件包",
  extracting: "解压插件包",
  verifying: "正在校验插件包",
  publishing: "正在安装插件包",
  activating: "安装软件内组件",
  reconciling: "刷新插件状态",
  removing: "移除插件",
  purging: "清理插件数据",
  completed: "安装完成",
};

function operationLabel(operation: PluginOperationV3) {
  if (operation.stage === "downloading") {
    if (operation.downloadStatus === "reconnecting") return "正在重连";
    if (operation.downloadStatus === "restarting") return "正在重新下载";
  }
  return stageLabels[operation.stage];
}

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
  operation: lastOperation,
  onCancel,
  onRetry,
  retryDisabled = false,
  onContinue,
  onDiscard,
  onDismiss,
  selection,
  submitting,
  starting,
  submittedId,
}: {
  readonly operation?: PluginOperationV3;
  readonly onCancel?: (operationId: string) => Promise<unknown>;
  readonly onRetry?: (operationId: string) => Promise<unknown>;
  readonly retryDisabled?: boolean;
  readonly onContinue?: () => void;
  readonly onDiscard?: () => void;
  readonly onDismiss?: () => void;
  readonly selection?: ReactNode;
  readonly submitting?: boolean;
  readonly starting?: boolean;
  readonly submittedId?: string;
}) {
  const percent = useInstallationProgress(
    starting ? undefined : lastOperation,
    submittedId,
  );
  const completed = lastOperation?.state === "succeeded" && percent === 100;
  const operation =
    starting ||
    (lastOperation?.state === "succeeded" && !completed) ||
    lastOperation?.discarded
      ? undefined
      : lastOperation;
  const [dismissedOperation, setDismissedOperation] = useState<string>();
  if (
    !operation ||
    completed ||
    (operation.kind !== "uninstall" && operation.targetVersion)
  ) {
    if (!operation && !starting) return null;
    const running = operation?.state === "running" && !selection;
    const paused = operation?.state === "cancelled";
    const action =
      operation?.kind === "update" && !operation.versionSelected
        ? "更新"
        : "安装";
    const target = operation?.targetVersion;
    const title = completed
      ? `${action}完成`
      : operation?.discarding && running
        ? "正在退出并恢复"
        : operation?.cancelRequested && running
          ? "当前步骤完成后暂停"
          : operation?.state === "failed"
            ? `${action}未完成`
            : operation?.state === "cancelled"
              ? `${action}已暂停`
              : selection
                ? "选择安装实例"
                : operation
                  ? operationLabel(operation)
                  : "正在提交";
    return (
      <section
        aria-label="插件安装状态"
        className="space-y-2 rounded-md border p-3"
      >
        <div className="flex min-h-8 flex-wrap items-center gap-2">
          <div role="status" className="mr-auto min-w-0 text-body">
            <span className="font-medium">{title}</span>
            {target ? (
              <span className="ml-2 text-muted-foreground">{target}</span>
            ) : null}
          </div>
          {running && operation?.canCancel && onCancel ? (
            <Button
              size="sm"
              variant="outline"
              disabled={submitting || operation.cancelRequested}
              onClick={() => void onCancel(operation.operationId)}
            >
              暂停
            </Button>
          ) : null}
          {operation?.canDiscard && onDiscard ? (
            <Button
              size="sm"
              variant="outline"
              disabled={submitting}
              onClick={onDiscard}
            >
              退出
            </Button>
          ) : null}
          {!operation?.discarding &&
          onContinue &&
          ((operation?.state === "cancelled" && !operation.discarded) ||
            operation?.state === "failed") ? (
            <Button size="sm" disabled={submitting} onClick={onContinue}>
              继续
            </Button>
          ) : null}
        </div>
        {operation?.message ? (
          <p role="alert" className="text-body text-destructive">
            {operation.message}
          </p>
        ) : null}
        {selection}
        <Progress
          aria-label={paused ? "已暂停的处理进度" : "处理进度"}
          value={percent ?? 0}
          className={
            paused
              ? "[&_[data-slot=progress-indicator]]:bg-[var(--ds-icon-subtle)]! [&_[data-slot=progress-indicator]]:animate-none!"
              : undefined
          }
        />
      </section>
    );
  }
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
            onClick={() => {
              setDismissedOperation(notificationKey);
              onDismiss?.();
            }}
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
  const completedBytes = Math.min(
    operation.bytesCompleted ?? 0,
    total ?? Number.MAX_SAFE_INTEGER,
  );
  const determinate =
    operation.stage === "downloading" && total != null && total > 0;
  const cancelling = operation.cancelRequested;

  return (
    <section
      aria-label={`插件${actionLabel}进度`}
      aria-live="polite"
      className="flex flex-col gap-3 rounded-[var(--ds-radius-medium)] border p-3"
      role="region"
    >
      <div className="flex items-center gap-2">
        <Badge variant="secondary">{operationLabel(operation)}</Badge>
        {operation.state === "queued" ? null : (
          <Spinner aria-label={`${actionLabel}进行中`} />
        )}
        <span className="text-body text-muted-foreground">
          {cancelling ? "正在取消…" : operationLabel(operation)}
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
      <Progress value={installing ? percent : null}>
        <ProgressLabel>处理进度</ProgressLabel>
        {installing ? <ProgressValue /> : null}
      </Progress>
      {determinate ? (
        <p className="text-body-small text-muted-foreground">
          {formatBytes(completedBytes)} / {formatBytes(total)}
        </p>
      ) : null}
    </section>
  );
}
