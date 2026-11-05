"use client";

import type { PropsWithChildren } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useThreadLoading } from "./thread-loading-context";

/** Presentation only: the existing runtime still owns readiness and recovery. */
export function ThreadLoadSkeleton({
  readOnly = false,
}: {
  readOnly?: boolean;
}) {
  return (
    <div
      role="status"
      aria-label="正在加载对话"
      aria-busy="true"
      className="mx-auto flex h-full min-h-0 w-full max-w-3xl flex-col gap-8 overflow-hidden p-6"
    >
      <div className="flex min-h-0 flex-1 flex-col gap-8 overflow-hidden">
        <Skeleton className="ml-auto h-10 w-2/5 shrink-0" />
        <div className="flex flex-col gap-3">
          <Skeleton className="h-4 w-11/12" />
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-4 w-3/5" />
        </div>
        <Skeleton className="ml-auto h-10 w-1/3 shrink-0" />
        <div className="flex flex-col gap-3">
          <Skeleton className="h-4 w-10/12" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      </div>
      {!readOnly && <Skeleton className="h-28 w-full shrink-0" />}
    </div>
  );
}

export function ThreadLoadView({
  failed = false,
  title,
  reason,
  onRetry,
}: {
  failed?: boolean;
  title?: string;
  reason?: string;
  onRetry?: () => void;
}) {
  if (!failed) return <ThreadLoadSkeleton />;
  return (
    <div className="grid h-full min-h-0 place-items-center p-6">
      <Alert className="max-w-md" variant="destructive">
        <AlertTitle>对话加载失败</AlertTitle>
        <AlertDescription>
          {reason ?? "无法读取本地对话，请重新加载。"}
        </AlertDescription>
        {title && (
          <p className="mt-2 truncate text-sm text-muted-foreground">{title}</p>
        )}
        {onRetry && (
          <Button className="mt-3" variant="outline" onClick={onRetry}>
            重新加载
          </Button>
        )}
      </Alert>
    </div>
  );
}

/** Hiding presentation must not unmount the authoritative runtime/read owners. */
export function ThreadLoadBoundary({ children }: PropsWithChildren) {
  const loading = useThreadLoading();
  const pending = loading != null && loading.state.phase !== "ready";
  const showPage =
    pending && (loading.state.phase === "failed" || loading.state.showLoading);
  // A cached target can paint immediately while its small control read finishes.
  // Interaction remains inert until recovery confirms the authoritative controls.
  const hidden = pending && (showPage || !loading.state.historyReady);
  return (
    <div className="relative h-full min-h-0" aria-busy={pending || undefined}>
      {showPage && (
        <ThreadLoadView
          failed={loading.state.phase === "failed"}
          title={loading.state.title}
          reason={
            loading.state.error === "timeout"
              ? "读取对话超时，请重新加载。"
              : undefined
          }
          onRetry={loading.retry}
        />
      )}
      <div
        hidden={hidden}
        inert={pending}
        aria-hidden={hidden || undefined}
        className="h-full min-h-0"
      >
        {children}
      </div>
    </div>
  );
}
