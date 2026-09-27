"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { SkillFilePreviewV1 } from "@/lib/skills/generated/host-contract";

export function SkillFilePreview({
  preview,
}: {
  readonly preview: SkillFilePreviewV1;
}) {
  if (preview.text == null)
    return (
      <p role="status" className="text-muted-foreground">
        此文件不可内联预览。
      </p>
    );
  if (preview.kind !== "markdown")
    return (
      <pre className="overflow-auto whitespace-pre-wrap break-all rounded-md bg-muted p-4 text-sm">
        {preview.text}
      </pre>
    );
  return (
    <article className="prose prose-sm dark:prose-invert max-w-none break-words [&_h1]:text-2xl [&_h2]:mt-6 [&_h2]:text-lg [&_li]:my-1">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        urlTransform={() => ""}
        components={{
          img: () => null,
          a: ({ children }) => <span>{children}</span>,
        }}
      >
        {preview.text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/u, "")}
      </ReactMarkdown>
    </article>
  );
}
