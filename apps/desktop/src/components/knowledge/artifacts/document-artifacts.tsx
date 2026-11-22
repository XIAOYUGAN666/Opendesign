"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import type { KnowledgeClient } from "@/lib/api-server/knowledge-client";
import type { KnowledgeSchema } from "@/lib/api-server/knowledge-contract";
import { compilationNames } from "@/components/knowledge/detail/knowledge-settings";
import { safeKnowledgeText } from "@/components/knowledge/shared/source-location";
import { ArtifactSources } from "./knowledge-artifacts";

export function DocumentArtifacts({
  client,
  baseId,
  documentId,
  versionId,
  onSource,
}: {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
  onSource: (source: KnowledgeSchema<"CompilationSource">) => void;
}) {
  const [page, setPage] = useState<KnowledgeSchema<"DocumentArtifactsPage">>();
  const [kind, setKind] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const parameters = new URLSearchParams({ offset: String(offset) });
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
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [baseId, client, documentId, kind, offset, versionId]);
  return (
    <section
      className="min-h-0 flex-1 overflow-auto p-4"
      aria-label="文档编译产物"
    >
      {error ? <p role="alert">编译产物读取失败。</p> : null}
      {!page && !error ? <p role="status">正在读取编译产物…</p> : null}
      {page?.kinds.length ? (
        <label className="grid gap-2">
          产物类型
          <select
            className="rounded-md border bg-background p-2"
            value={kind}
            onChange={(event) => {
              setKind(event.target.value);
              setOffset(0);
            }}
          >
            <option value="">全部</option>
            {page.kinds.map((key) => (
              <option key={key} value={key}>
                {compilationNames[key]}
              </option>
            ))}
          </select>
        </label>
      ) : page ? (
        <p>这个版本没有已发布的编译产物。</p>
      ) : null}
      {page?.items.map(({ kind, record }) => (
        <article key={record.id} className="my-3 rounded-md border p-3">
          <h3 className="font-medium">{safeKnowledgeText(record.title)}</h3>
          <p className="text-sm text-muted-foreground">
            {compilationNames[kind]}
          </p>
          {record.text ? (
            <p className="whitespace-pre-wrap break-words text-sm">
              {safeKnowledgeText(record.text)}
            </p>
          ) : null}
          <ArtifactSources sources={record.sources ?? []} onSource={onSource} />
        </article>
      ))}
      <div className="flex gap-2">
        {offset ? (
          <Button
            size="sm"
            variant="outline"
            onClick={() => setOffset(Math.max(0, offset - 20))}
          >
            上一页
          </Button>
        ) : null}
        {page?.nextOffset != null ? (
          <Button
            size="sm"
            variant="outline"
            onClick={() => setOffset(page.nextOffset!)}
          >
            下一页
          </Button>
        ) : null}
      </div>
    </section>
  );
}
