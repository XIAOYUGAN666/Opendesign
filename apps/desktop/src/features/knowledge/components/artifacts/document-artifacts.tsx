"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type { KnowledgeSchema } from "@/features/knowledge/knowledge-contract";
import { compilationNames } from "@/features/knowledge/components/detail/knowledge-settings";
import { safeKnowledgeText } from "@/features/knowledge/components/shared/source-location";
import { ArtifactSkeleton, ArtifactSources } from "./knowledge-artifacts";
import {
  ReaderFooter,
  ReaderPageLabel,
  ReaderPageSteps,
} from "@/features/knowledge/components/reader/reader-navigation";

const PAGE_SIZE = 20;

export function DocumentArtifacts({
  client,
  baseId,
  documentId,
  versionId,
  onSource,
  renderControls,
}: {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
  onSource: (source: KnowledgeSchema<"CompilationSource">) => void;
  renderControls: (filter?: ReactNode) => ReactNode;
}) {
  const [page, setPage] = useState<KnowledgeSchema<"DocumentArtifactsPage">>();
  const [kind, setKind] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState(false);
  const viewport = useRef<HTMLDivElement | null>(null);
  const selectedKind = page?.kinds.find((key) => key === kind);
  useEffect(() => {
    const controller = new AbortController();
    const parameters = new URLSearchParams({
      offset: String(offset),
      limit: String(PAGE_SIZE),
    });
    if (kind) parameters.set("kind", kind);
    void client
      .getDocumentArtifacts(
        baseId,
        documentId,
        versionId,
        parameters,
        controller.signal,
      )
      .then((value) => {
        if (!controller.signal.aborted) {
          setPage(value);
          setError(false);
          if (viewport.current) viewport.current.scrollTop = 0;
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [baseId, client, documentId, kind, offset, versionId]);
  return (
    <section className="flex min-h-0 flex-1 flex-col" aria-label="文档编译产物">
      {renderControls(
        page?.kinds.length ? (
          <Select
            value={kind || "all"}
            onValueChange={(value) => {
              if (value === null) return;
              setKind(value === "all" ? "" : value);
              setOffset(0);
            }}
          >
            <SelectTrigger size="sm" aria-label="产物类型">
              <SelectValue>
                {selectedKind ? compilationNames[selectedKind] : "全部产物"}
              </SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                <SelectItem value="all">全部产物</SelectItem>
                {page.kinds.map((key) => (
                  <SelectItem key={key} value={key}>
                    {compilationNames[key]}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
        ) : undefined,
      )}
      <div
        ref={viewport}
        className="min-h-0 flex-1 space-y-3 overflow-auto bg-muted p-4"
      >
        {error ? <p role="alert">编译产物读取失败。</p> : null}
        {!page && !error ? (
          <ArtifactSkeleton label="正在读取编译产物" count={3} />
        ) : null}
        {page && !page.items.length && !error ? (
          <p>这个版本没有已发布的编译产物。</p>
        ) : null}
        {page?.items.map(({ kind, record }) => (
          <article key={record.id} className="rounded-md border bg-card p-3">
            <h3 className="font-medium">{safeKnowledgeText(record.title)}</h3>
            <p className="text-sm text-muted-foreground">
              {compilationNames[kind]}
            </p>
            {record.text ? (
              <p className="whitespace-pre-wrap break-words text-sm">
                {safeKnowledgeText(record.text)}
              </p>
            ) : null}
            <ArtifactSources
              sources={record.sources ?? []}
              onSource={onSource}
            />
          </article>
        ))}
      </div>
      <ReaderFooter label="编译产物分页">
        {page && !!page.items.length && (
          <ReaderPageSteps
            onPrevious={
              offset
                ? () => setOffset(Math.max(0, offset - PAGE_SIZE))
                : undefined
            }
            onNext={
              page.nextOffset != null
                ? () => setOffset(page.nextOffset!)
                : undefined
            }
          >
            <ReaderPageLabel page={Math.floor(offset / PAGE_SIZE) + 1} />
          </ReaderPageSteps>
        )}
      </ReaderFooter>
    </section>
  );
}
