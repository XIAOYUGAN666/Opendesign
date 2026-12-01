"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import {
  DEFAULT_KNOWLEDGE_CHUNK_PAGE_SIZE,
  type KnowledgeChunkContent,
  type KnowledgeChunkView,
  type KnowledgeSchema,
} from "@/features/knowledge/knowledge-contract";
import { formatKnowledgeLocation } from "@/features/knowledge/components/shared/source-location";
import { ChunkContent, readChunkContent } from "./chunk-content";
import {
  ReaderFooter,
  ReaderPageSelect,
  ReaderPageSizeSelect,
  ReaderPageSteps,
} from "./reader-navigation";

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
    <div role="status" aria-label="正在读取原文" aria-busy="true">
      <Skeleton className="h-20 w-full" />
    </div>
  );
}

export function StructuredSourcePreview({
  client,
  baseId,
  documentId,
  versionId,
  focus,
  expectedBlockId,
  onDownload,
}: Context & {
  focus: KnowledgeChunkView["location"] | undefined;
  expectedBlockId?: string;
  onDownload: () => Promise<void>;
}) {
  const [result, setResult] =
    useState<KnowledgeSchema<"KnowledgeSourcePage">>();
  const [navigation, setNavigation] = useState<{
    page: number;
    focus: string;
  }>();
  const [error, setError] = useState(false);
  const [pageSize, setPageSize] = useState(DEFAULT_KNOWLEDGE_CHUNK_PAGE_SIZE);
  const page = result?.pageSize === pageSize ? result : undefined;
  const anchor = useRef<HTMLDivElement | null>(null);
  const viewport = useRef<HTMLDivElement | null>(null);
  const focusKey = focus ? JSON.stringify(focus) : "";
  const focusedBlockId = expectedBlockId
    ? page?.items.find((row) => row.chunkId === expectedBlockId)?.chunkId
    : page?.locatedChunkId;
  const requestedPage =
    navigation?.focus === focusKey ? navigation.page : undefined;
  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams({ pageSize: String(pageSize) });
    if (focusKey) query.set("focus", focusKey);
    if (requestedPage) query.set("page", String(requestedPage));
    void client
      .getSourcePage(baseId, documentId, versionId, query, controller.signal)
      .then((value) => {
        if (value.versionId !== versionId || value.pageSize !== pageSize)
          throw new Error("Different source page");
        if (!controller.signal.aborted) {
          setError(false);
          setResult(value);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [
    baseId,
    client,
    documentId,
    focusKey,
    pageSize,
    requestedPage,
    versionId,
  ]);
  useEffect(() => {
    if (anchor.current) anchor.current.scrollIntoView({ block: "center" });
    else if (viewport.current) viewport.current.scrollTop = 0;
  }, [page]);
  const move = (number: number) =>
    setNavigation({ page: number, focus: focusKey });

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div
        ref={viewport}
        className="min-h-0 flex-1 space-y-3 overflow-auto bg-muted p-4"
        aria-label="原始分块列表"
      >
        {!page && !error && (
          <div
            role="status"
            aria-label="正在读取原始分块"
            aria-busy="true"
            className="space-y-3"
          >
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
        )}
        {error ? <p role="alert">此版本的预览暂不可读。</p> : null}
        {page && !error
          ? page.items.map((row) => {
              const selected = focusedBlockId === row.chunkId;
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
        {page && !page.items.length ? (
          <p>此版本没有可呈现的预览内容。</p>
        ) : null}
        {(focusKey || expectedBlockId) &&
        page &&
        !focusedBlockId &&
        requestedPage === undefined ? (
          <p role="status">
            {expectedBlockId
              ? "当前版本无法确认该分块，可切换到原文预览核对。"
              : "预览中没有对应的精确位置，可下载原件。"}
          </p>
        ) : null}
      </div>
      <ReaderFooter
        label="原始分块分页"
        end={
          <ReaderPageSizeSelect
            label="每页原始分块数量"
            pageSize={pageSize}
            onPageSize={(size) => {
              setNavigation(undefined);
              setPageSize(size);
              setError(false);
            }}
          />
        }
        start={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void onDownload().catch(() => undefined)}
          >
            下载原件
          </Button>
        }
      >
        {page && !error && (
          <ReaderPageSteps
            onPrevious={page.page > 1 ? () => move(page.page - 1) : undefined}
            onNext={
              page.page < page.pages ? () => move(page.page + 1) : undefined
            }
          >
            <ReaderPageSelect
              label="原始分块页码"
              page={page.page}
              total={page.pages}
              onPage={move}
            />
          </ReaderPageSteps>
        )}
      </ReaderFooter>
    </div>
  );
}
