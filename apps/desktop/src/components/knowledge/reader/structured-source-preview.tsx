"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { KnowledgeClient } from "@/lib/api-server/knowledge-client";
import {
  type KnowledgeChunkContent,
  type KnowledgeChunkView,
  type KnowledgeSchema,
} from "@/lib/api-server/knowledge-contract";
import { formatKnowledgeLocation } from "@/components/knowledge/shared/source-location";
import { ChunkContent, readChunkContent } from "./chunk-content";

type Context = {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
};

function SourceBody({
  client,
  baseId,
  documentId,
  row,
}: Omit<Context, "versionId"> & { row: KnowledgeChunkView }) {
  const [content, setContent] = useState<KnowledgeChunkContent | undefined>(
    row.content ?? undefined,
  );
  const [error, setError] = useState(false);
  useEffect(() => {
    if (row.content || !row.contentAssetId) return;
    const controller = new AbortController();
    void readChunkContent(
      { client, baseId, documentId, versionId: row.versionId },
      row,
      controller.signal,
    )
      .then((value) => {
        if (!controller.signal.aborted) setContent(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [baseId, client, documentId, row]);
  return content ? (
    <ChunkContent
      compact={false}
      client={client}
      baseId={baseId}
      documentId={documentId}
      versionId={row.versionId}
      content={content}
    />
  ) : error ? (
    <p>此处原文暂不可读。</p>
  ) : (
    <p>正在读取原文…</p>
  );
}

export function StructuredSourcePreview({
  client,
  baseId,
  documentId,
  versionId,
  focus,
  onDownload,
}: Context & {
  focus: KnowledgeChunkView["location"] | undefined;
  onDownload: () => Promise<void>;
}) {
  const [page, setPage] = useState<KnowledgeSchema<"KnowledgeSourcePage">>();
  const [navigation, setNavigation] = useState<{
    page: number;
    focus: string;
  }>();
  const [error, setError] = useState(false);
  const anchor = useRef<HTMLDivElement | null>(null);
  const focusKey = focus ? JSON.stringify(focus) : "";
  const requestedPage =
    navigation?.focus === focusKey ? navigation.page : undefined;
  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams();
    if (focusKey) query.set("focus", focusKey);
    if (requestedPage) query.set("page", String(requestedPage));
    void client
      .getSourcePage(baseId, documentId, versionId, query, controller.signal)
      .then((value) => {
        if (value.versionId !== versionId) throw new Error("Different version");
        if (!controller.signal.aborted) {
          setError(false);
          setPage(value);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [baseId, client, documentId, focusKey, requestedPage, versionId]);
  useEffect(() => {
    anchor.current?.scrollIntoView({ block: "center" });
  }, [page]);
  const move = (number: number) =>
    setNavigation({ page: number, focus: focusKey });

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={() => void onDownload().catch(() => undefined)}
        >
          下载原件
        </Button>
        {page ? (
          <>
            <Button
              size="sm"
              variant="outline"
              disabled={page.page <= 1}
              onClick={() => move(page.page - 1)}
            >
              上一页
            </Button>
            <span className="text-sm">
              第 {page.page} 页／{page.pages} 页
            </span>
            <Button
              size="sm"
              variant="outline"
              disabled={page.page >= page.pages}
              onClick={() => move(page.page + 1)}
            >
              下一页
            </Button>
          </>
        ) : null}
      </div>
      {error ? <p role="alert">此版本的预览暂不可读。</p> : null}
      {page && !error
        ? page.items.map((row) => {
            const selected = page.locatedChunkId === row.chunkId;
            return (
              <div
                key={row.chunkId}
                ref={selected ? anchor : undefined}
                data-evidence-anchor={selected || undefined}
                className={`space-y-2 rounded-md border bg-background p-3 ${selected ? "border-[var(--ds-border-selected)]" : ""}`}
              >
                <p className="text-sm text-muted-foreground">
                  {formatKnowledgeLocation(row.location)}
                </p>
                <SourceBody
                  client={client}
                  baseId={baseId}
                  documentId={documentId}
                  row={row}
                />
              </div>
            );
          })
        : null}
      {page && !page.items.length ? <p>此版本没有可呈现的预览内容。</p> : null}
      {focusKey &&
      page &&
      !page.locatedChunkId &&
      requestedPage === undefined ? (
        <p role="status">预览中没有对应的精确位置，可下载原件。</p>
      ) : null}
    </div>
  );
}
