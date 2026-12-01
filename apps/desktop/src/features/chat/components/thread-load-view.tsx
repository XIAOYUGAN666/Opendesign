"use client";

import type { PropsWithChildren } from "react";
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
  connectionUnavailable = false,
  onRetry,
}: {
  failed?: boolean;
  title?: string;
  connectionUnavailable?: boolean;
  onRetry?: (() => void) | undefined;
}) {
  if (!failed) return <ThreadLoadSkeleton />;
  return (
    <div className="grid h-full min-h-0 place-items-center overflow-y-auto p-4 sm:p-6">
      <div
        role="alert"
        className="flex w-full max-w-sm flex-col items-center gap-3 text-center"
      >
        <h2 className="text-body-large font-[number:var(--ds-font-weight-medium)] text-foreground">
          {connectionUnavailable ? "暂时无法连接对话" : "对话加载失败"}
        </h2>
        {title && (
          <p className="max-w-full truncate text-sm text-muted-foreground">
            {title}
          </p>
        )}
        {onRetry ? (
          <Button onClick={onRetry}>
            {connectionUnavailable ? "重试" : "重新加载"}
          </Button>
        ) : (
          <p className="text-sm text-muted-foreground">请稍后再试。</p>
        )}
      </div>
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
  // Keep the mounted viewport sized while it is hidden so its observers stay stable.
  const hidden = pending && (showPage || !loading.state.historyReady);
  return (
    <div className="relative h-full min-h-0" aria-busy={pending || undefined}>
      {showPage && (
        <div className="absolute inset-0">
          <ThreadLoadView
            failed={loading.state.phase === "failed"}
            title={loading.state.title}
            onRetry={loading.retry}
          />
        </div>
      )}
      <div
        inert={pending}
        aria-hidden={hidden || undefined}
        className="h-full min-h-0"
        style={{ visibility: hidden ? "hidden" : undefined }}
      >
        {children}
      </div>
    </div>
  );
}
