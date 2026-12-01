"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type { KnowledgeSchema } from "@/features/knowledge/knowledge-contract";
import { DocumentReader } from "./document-reader";

export function ReferenceReader({
  client,
  baseId,
  documentId,
  versionId,
  locations,
  sourceBlockId,
  onBack,
}: {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
  locations: KnowledgeSchema<"KnowledgeChunkView">["location"][];
  sourceBlockId?: string;
  onBack: () => void;
}) {
  const [source, setSource] =
    useState<KnowledgeSchema<"KnowledgeDownloadView">>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void client
      .getDownload(baseId, documentId, versionId, controller.signal)
      .then((value) => {
        if (value.versionId !== versionId) throw new Error("Different version");
        if (!controller.signal.aborted) setSource(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [baseId, client, documentId, versionId]);
  if (source)
    return (
      <DocumentReader
        client={client}
        baseId={baseId}
        fixedVersion={versionId}
        document={{
          id: documentId,
          displayName: source.filename,
          sourceMimeType: source.mediaType,
          currentVersionId: versionId,
        }}
        initialLocations={locations}
        sourceBlockId={sourceBlockId}
        onBack={onBack}
      />
    );
  return (
    <div className="p-6">
      {error ? (
        <p role="alert">原件或对应版本已不可读。</p>
      ) : (
        <div
          role="status"
          aria-label="正在读取引用的原件"
          aria-busy="true"
          className="space-y-4"
        >
          <Skeleton className="h-8 w-2/5" />
          <div className="grid grid-cols-2 gap-4">
            <Skeleton className="h-80" />
            <Skeleton className="h-80" />
          </div>
        </div>
      )}
      <Button variant="link" onClick={onBack}>
        返回
      </Button>
    </div>
  );
}
