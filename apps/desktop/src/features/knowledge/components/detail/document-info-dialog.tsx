"use client";
import { useEffect, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  KnowledgeStatusBadge,
  knowledgeStatusLabel,
} from "@/features/knowledge/components/shared/status-badge";
import type { KnowledgeDocumentInfo } from "@/features/knowledge/knowledge-contract";

export function DocumentInfoDialog({
  documentId,
  load,
  onClose,
}: {
  documentId: string | null;
  load: (id: string, signal?: AbortSignal) => Promise<KnowledgeDocumentInfo>;
  onClose: () => void;
}) {
  const [data, setData] = useState<KnowledgeDocumentInfo | null>(null),
    [error, setError] = useState(false),
    [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!documentId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function read() {
      try {
        const info = await load(documentId!, controller.signal);
        if (controller.signal.aborted) return;
        setData(info);
        setError(false);
        const stage = info.document.latestIngestion?.stage;
        if (
          stage &&
          ![
            "published",
            "duplicate",
            "canceled",
            "retryable_failed",
            "terminal_failed",
            "action_required",
          ].includes(stage)
        )
          timer = setTimeout(() => void read(), 2000);
      } catch {
        if (!controller.signal.aborted) setError(true);
      }
    }
    void read();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [documentId, load, revision]);
  const info = data?.document.id === documentId ? data : null;
  const fields = info
    ? [
        ["文件名", info.document.displayName],
        ["文件类型", info.document.sourceMimeType ?? "—"],
        [
          "文件大小",
          info.document.sourceSizeBytes === null ||
          info.document.sourceSizeBytes === undefined
            ? "—"
            : `${(info.document.sourceSizeBytes / 1024 / 1024).toFixed(2)} MB`,
        ],
        ["分块数", info.document.chunkCount ?? "—"],
        ["上传时间", new Date(info.document.createdAt).toLocaleString("zh-CN")],
        [
          "开始时间",
          info.startedAt
            ? new Date(info.startedAt).toLocaleString("zh-CN")
            : "—",
        ],
        [
          "耗时",
          info.startedAt && info.finishedAt
            ? `${Math.max(0, (Date.parse(info.finishedAt) - Date.parse(info.startedAt)) / 1000).toFixed(1)} 秒`
            : "—",
        ],
      ]
    : [];
  return (
    <Dialog
      open={!!documentId}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>文档信息</DialogTitle>
        </DialogHeader>
        {error ? (
          <p role="alert">
            信息读取失败{" "}
            <Button
              variant="link"
              onClick={() => setRevision((value) => value + 1)}
            >
              重试
            </Button>
          </p>
        ) : info ? (
          <>
            <dl className="grid min-w-0 grid-cols-2 gap-x-8 gap-y-5">
              {fields.map(([label, value]) => (
                <div key={label}>
                  <dt className="mb-1 text-xs text-muted-foreground">
                    {label}
                  </dt>
                  <dd className="break-words text-sm">{value}</dd>
                </div>
              ))}
              <div>
                <dt className="mb-1 text-xs text-muted-foreground">状态</dt>
                <dd>
                  <KnowledgeStatusBadge
                    coverage={info.document.indexCoverage}
                    status={
                      info.document.latestIngestion?.stage ??
                      info.document.state
                    }
                  />
                </dd>
              </div>
            </dl>
            <section className="flex min-h-0 flex-col gap-2">
              <h3 className="text-sm font-medium">处理日志</h3>
              <div className="max-h-64 overflow-auto rounded-[var(--ds-radius-large)] bg-muted p-3 text-body-small">
                {(info.logs ?? []).length ? (
                  (info.logs ?? []).map((log, index) => (
                    <div key={`${log.time}-${index}`}>
                      <time>
                        {new Date(log.time).toLocaleTimeString("zh-CN")}
                      </time>
                      　{knowledgeStatusLabel(log.stage)} · {log.stage}
                      {log.errorCategory ? ` · ${log.errorCategory}` : ""}
                    </div>
                  ))
                ) : (
                  <p className="text-muted-foreground">暂无处理日志</p>
                )}
              </div>
            </section>
          </>
        ) : (
          <Skeleton className="h-64" />
        )}
        <DialogFooter>
          <DialogClose render={<Button variant="outline" />}>关闭</DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
