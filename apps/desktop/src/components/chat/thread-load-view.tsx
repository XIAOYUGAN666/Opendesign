"use client";

import type { PropsWithChildren } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { useThreadLoading } from "./thread-loading-context";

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
  return (
    <div className="grid h-full min-h-0 place-items-center p-6">
      {failed ? (
        <Alert className="max-w-md" variant="destructive">
          <AlertTitle>对话加载失败</AlertTitle>
          <AlertDescription>
            {reason ?? "无法读取本地对话，请重新加载。"}
          </AlertDescription>
          {title && (
            <p className="mt-2 truncate text-sm text-muted-foreground">
              {title}
            </p>
          )}
          {onRetry && (
            <Button className="mt-3" variant="outline" onClick={onRetry}>
              重新加载
            </Button>
          )}
        </Alert>
      ) : (
        <div
          role="status"
          aria-live="polite"
          className="flex max-w-md flex-col items-center gap-3 text-center"
        >
          <Spinner aria-hidden="true" role="presentation" />
          <p>正在加载对话…</p>
          {reason && <p className="text-sm text-muted-foreground">{reason}</p>}
          {title && (
            <p className="max-w-full truncate text-sm text-muted-foreground">
              {title}
            </p>
          )}
        </div>
      )}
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
