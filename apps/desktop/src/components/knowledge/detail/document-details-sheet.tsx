"use client";

import { useState } from "react";

import { KnowledgeStatusBadge } from "@/components/knowledge/shared/status-badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import type {
  KnowledgeDocumentDetail,
  KnowledgeDocumentSummary,
} from "@/lib/api-server/knowledge-contract";

export function DocumentDetailsSheet({
  document,
  load,
}: {
  readonly document: KnowledgeDocumentSummary;
  readonly load: () => Promise<KnowledgeDocumentDetail>;
}) {
  const [detail, setDetail] = useState<KnowledgeDocumentDetail | null>(null);
  const [error, setError] = useState(false);
  return (
    <Sheet
      onOpenChange={(open) => {
        if (open && !detail)
          void load()
            .then(setDetail)
            .catch(() => setError(true));
      }}
    >
      <SheetTrigger render={<Button size="sm" variant="ghost" />}>
        查看详情
      </SheetTrigger>
      <SheetContent className="overflow-y-auto">
        <SheetHeader>
          <SheetTitle>{document.displayName}</SheetTitle>
          <SheetDescription>文档版本与索引计数</SheetDescription>
        </SheetHeader>
        <div className="flex flex-col gap-3 px-4">
          <KnowledgeStatusBadge status={document.state} />
          {error ? (
            <p role="alert">详情暂时不可用</p>
          ) : detail ? (
            detail.versions.map((version) => (
              <section
                key={version.id}
                aria-label={`版本 ${version.versionNumber}`}
                className="rounded-lg border p-3"
              >
                <p className="font-medium">版本 {version.versionNumber}</p>
                <p className="text-sm text-muted-foreground">
                  {version.blockCount} 块 · {version.chunkCount} 分块 ·{" "}
                  {version.pointCount} 向量
                </p>
                <KnowledgeStatusBadge status={version.publishState} />
              </section>
            ))
          ) : (
            <p aria-live="polite">正在加载…</p>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
