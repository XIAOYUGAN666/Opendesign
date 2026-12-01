"use client";
import { useEffect, useState } from "react";
import DOMPurify from "dompurify";
import katex from "katex";
import "katex/dist/katex.min.css";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import {
  parseKnowledgeSchema,
  type KnowledgeChunkContent,
  type KnowledgeChunkView,
} from "@/features/knowledge/knowledge-contract";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";

export const KIND_LABELS = {
  text_chunk: "文本",
  image: "图片",
  chart: "图表",
  table: "表格",
  formula: "公式",
  code: "代码",
  auxiliary: "辅助内容",
} as const;
type Context = {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
};
export async function readChunkContent(
  context: Context,
  chunk: KnowledgeChunkView,
  signal?: AbortSignal,
): Promise<KnowledgeChunkContent> {
  if (chunk.content) return chunk.content;
  if (!chunk.contentAssetId) throw new Error("Content unavailable");
  const response = await context.client.readKnowledgeAsset(
    context.baseId,
    context.documentId,
    context.versionId,
    chunk.contentAssetId,
    { signal },
  );
  return parseKnowledgeSchema("KnowledgeChunkCreate", {
    chunkId: chunk.chunkId,
    content: await response.json(),
  }).content;
}
export function ChunkContent({
  content,
  compact = false,
  ...context
}: Context & { content: KnowledgeChunkContent; compact?: boolean }) {
  const visual = "assetIds" in content ? (content.assetIds ?? []) : [];
  const text = "text" in content ? content.text : null;
  const shortened =
    compact &&
    ["text_chunk", "code", "auxiliary"].includes(content.kind) &&
    !!text &&
    text.length > 600;
  const html = "html" in content ? content.html : null;
  const math =
    content.kind === "formula" && content.latex
      ? katex.renderToString(content.latex, {
          trust: false,
          throwOnError: false,
          displayMode: true,
        })
      : null;
  return (
    <div className="flex min-w-0 flex-col gap-3 text-body">
      {visual.map((asset) => (
        <ChunkImage key={asset} assetId={asset} {...context} />
      ))}
      {html ? (
        <div
          className="max-w-full overflow-x-auto [&_table]:w-full [&_table]:border-collapse [&_td]:border [&_td]:p-2 [&_th]:border [&_th]:p-2"
          dangerouslySetInnerHTML={{
            __html: DOMPurify.sanitize(html, {
              USE_PROFILES: { html: true },
              FORBID_TAGS: [
                "style",
                "form",
                "input",
                "button",
                "iframe",
                "object",
                "embed",
                "img",
                "video",
                "audio",
              ],
              FORBID_ATTR: ["src", "href", "srcset", "style"],
            }),
          }}
        />
      ) : null}
      {math ? (
        <div
          className="max-w-full overflow-x-auto"
          dangerouslySetInnerHTML={{ __html: math }}
        />
      ) : null}
      {text !== null ? (
        content.kind === "code" ? (
          <pre className="max-w-full overflow-x-auto rounded-[var(--ds-radius-medium)] bg-muted p-3 text-code whitespace-pre">
            <code>{shortened ? text.slice(0, 600) + "…" : text}</code>
          </pre>
        ) : (
          <div className="whitespace-pre-wrap break-words">
            {shortened ? text.slice(0, 600) + "…" : text}
          </div>
        )
      ) : null}
      {"caption" in content && content.caption ? (
        <p className="whitespace-pre-wrap">{content.caption}</p>
      ) : null}
      {"recognizedText" in content && content.recognizedText ? (
        <p className="whitespace-pre-wrap">{content.recognizedText}</p>
      ) : null}
      {"footnotes" in content && content.footnotes ? (
        <p className="whitespace-pre-wrap text-xs text-muted-foreground">
          {content.footnotes}
        </p>
      ) : null}
    </div>
  );
}
function ChunkImage({ assetId, ...context }: Context & { assetId: string }) {
  const [image, setImage] = useState<string | null>(null),
    [error, setError] = useState(false),
    [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let url: string | undefined;
    void context.client
      .readKnowledgeAsset(
        context.baseId,
        context.documentId,
        context.versionId,
        assetId,
        { signal: controller.signal },
      )
      .then((response) => response.blob())
      .then((blob) => {
        url = URL.createObjectURL(blob);
        if (controller.signal.aborted) URL.revokeObjectURL(url);
        else {
          setImage(url);
          setError(false);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [
    context.client,
    context.baseId,
    context.documentId,
    context.versionId,
    assetId,
    retry,
  ]);
  if (error)
    return (
      <Button variant="outline" onClick={() => setRetry((value) => value + 1)}>
        图片读取失败，重试
      </Button>
    );
  if (!image) return <Skeleton className="h-40 w-full" />;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- scoped original media; static export has no optimizer
    <img
      src={image}
      alt="原文图像"
      className="mx-auto h-auto max-w-full rounded-[var(--ds-radius-medium)] object-contain"
    />
  );
}
