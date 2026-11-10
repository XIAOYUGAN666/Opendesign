"use client";

import {
  TextMessagePartProvider,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import type { ReactNode } from "react";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import { DesktopExternalLink } from "@/components/desktop-external-link";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { parseWebReadArtifact } from "@/lib/agent-server/web-tool-contract";
import { ToolCallFrame } from "./tool-call-frame";

function safeWebUrl(value: string | undefined): string | undefined {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    if (
      !["http:", "https:"].includes(url.protocol) ||
      url.username ||
      url.password
    )
      return undefined;
    return value;
  } catch {
    return undefined;
  }
}

function SourceLink({
  href,
  children,
}: {
  href?: string;
  children?: ReactNode;
}) {
  const safe = safeWebUrl(href);
  return safe ? (
    <DesktopExternalLink
      href={safe}
      target="_blank"
      rel="noopener noreferrer"
      className="break-all hover:underline"
    >
      {children}
    </DesktopExternalLink>
  ) : (
    <span>{children}</span>
  );
}

// The installed Markdown element's public component seam keeps code rendering,
// while external evidence cannot initiate image/media requests or unsafe links.
const evidenceComponents = {
  a: SourceLink,
  img: ({ alt }: { alt?: string }) => <span>{alt}</span>,
};

export const WebReadToolUI: ToolCallMessagePartComponent = (part) => {
  const failed = part.isError || part.status.type === "incomplete";
  const artifact =
    !failed && part.status.type === "complete"
      ? parseWebReadArtifact(part.artifact)
      : undefined;
  const result = artifact?.result;
  return (
    <ToolCallFrame part={part}>
      {failed ? (
        <></>
      ) : !result ? (
        <>
          <p className="text-xs text-muted-foreground">
            {part.status.type === "running"
              ? "等待返回结果"
              : part.status.type === "requires-action"
                ? "等待批准后执行"
                : "无法验证网页证据"}
          </p>
          {part.status.type === "complete" && (
            <ToolFallback.Result
              result={typeof part.result === "string" ? part.result : undefined}
            />
          )}
        </>
      ) : (
        <div className="flex flex-col gap-3 text-sm">
          {result.operation === "search" ? (
            <>
              <p className="break-words">{result.query}</p>
              {result.results.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  没有找到匹配结果
                </p>
              ) : (
                <div className="flex flex-col gap-3">
                  {result.results.map((source, index) => (
                    <article
                      key={`${source.url}-${index}`}
                      className="flex flex-col gap-1"
                    >
                      <SourceLink href={source.url}>{source.title}</SourceLink>
                      <p className="break-all text-xs text-muted-foreground">
                        {source.url}
                      </p>
                      <p className="whitespace-pre-wrap">{source.snippet}</p>
                      <p className="text-xs text-muted-foreground">
                        {source.published_at
                          ? `${source.published_at} 发布`
                          : "发布日期未知"}
                      </p>
                    </article>
                  ))}
                </div>
              )}
            </>
          ) : "content" in result ? (
            <>
              <SourceLink href={result.url}>{result.title}</SourceLink>
              <p className="break-all text-xs text-muted-foreground">
                {result.url}
              </p>
              <p className="text-xs text-muted-foreground">
                字符范围 [{result.start_char}, {result.end_char}) / 共{" "}
                {result.total_chars} 字符
              </p>
              <p className="text-xs text-muted-foreground">
                {result.next_start_char != null
                  ? `还有内容 · 下一偏移 ${result.next_start_char}`
                  : "EOF · 已到正文末尾"}
              </p>
              <p className="break-all text-xs text-muted-foreground">
                SHA-256: {result.content_sha256}
              </p>
              <div className="max-h-[min(280px,35vh)] overflow-auto">
                <TextMessagePartProvider text={result.content}>
                  <MarkdownText components={evidenceComponents} />
                </TextMessagePartProvider>
              </div>
              <details>
                <summary className="cursor-pointer text-xs">
                  Markdown 原文
                </summary>
                <pre
                  data-slot="web-read-raw"
                  className="max-h-[min(280px,35vh)] overflow-auto font-mono text-xs whitespace-pre"
                >
                  {result.content}
                </pre>
              </details>
            </>
          ) : null}
          <p className="text-xs text-muted-foreground">
            抓取时间：{result.fetched_at}
          </p>
        </div>
      )}
    </ToolCallFrame>
  );
};
