"use client";

import { PreviewCard } from "@base-ui/react/preview-card";
import {
  TextMessagePartProvider,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import { Check, Copy, ExternalLink, Globe } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { DesktopExternalLink } from "@/components/desktop-external-link";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import { parseWebReadArtifact } from "@/lib/agent-server/web-tool-contract";
import { cn } from "@/lib/utils";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import { Source } from "@/components/assistant-ui/elements/sources.aui";
import { SyntaxHighlighter } from "@/components/assistant-ui/elements/syntax-highlighter";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { TooltipIconButton } from "@/components/assistant-ui/elements/tooltip-icon-button";
import { ToolCallFrame } from "./tool-call-frame";
import styles from "./web-read-tool-ui.module.css";

const scrollRegion =
  "max-h-[min(280px,35vh)] min-w-0 overflow-auto overscroll-contain [scrollbar-gutter:stable] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring";

function safeWebUrl(value: string | undefined): string | undefined {
  if (!value) return undefined;
  const url = URL.parse(value);
  if (
    url &&
    ["http:", "https:"].includes(url.protocol) &&
    !url.username &&
    !url.password
  )
    return value;
  return undefined;
}

function CopyWebText({ text, subject }: { text: string; subject: string }) {
  const { isCopied, copyToClipboard } = useCopyToClipboard();
  return (
    <TooltipIconButton
      className={styles.copy}
      tooltip={isCopied ? "已复制" + subject : "复制" + subject}
      onClick={() => copyToClipboard(text)}
    >
      {isCopied ? <Check aria-hidden /> : <Copy aria-hidden />}
    </TooltipIconButton>
  );
}

function SourceText({
  children,
  className,
}: {
  children: string;
  className?: string;
}) {
  const viewportRef = useRef<HTMLSpanElement>(null);
  const textRef = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const viewport = viewportRef.current!;
    const text = textRef.current!;
    function measure() {
      const distance = Math.max(0, text.scrollWidth - viewport.clientWidth);
      viewport.dataset.overflow = String(distance > 0);
      viewport.style.setProperty("--source-distance", "-" + distance + "px");
      viewport.style.setProperty("--source-duration", distance / 40 + "s");
    }
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(viewport);
    observer.observe(text);
    return () => observer.disconnect();
  }, [children]);

  return (
    <span ref={viewportRef} className={cn(styles.sourceText, className)}>
      <span ref={textRef}>{children}</span>
    </span>
  );
}

function EvidenceLink({
  href,
  children,
}: {
  href?: string;
  children?: ReactNode;
}) {
  const url = safeWebUrl(href);
  return url ? (
    <DesktopExternalLink href={url} target="_blank" rel="noopener noreferrer">
      {children}
    </DesktopExternalLink>
  ) : (
    <span>{children}</span>
  );
}

// The Markdown element continues to own code and rich text. Evidence never
// starts automatic image requests or turns unsafe URLs into navigation.
const evidenceComponents = {
  a: EvidenceLink,
  img: ({ alt }: { alt?: string }) => <span>{alt}</span>,
};

function ReadSource({ title, url }: { title: string; url: string }) {
  const href = safeWebUrl(url);
  if (!href) return <span>{title}</span>;
  return (
    <div
      className={cn(
        styles.copyGroup,
        "flex min-w-0 items-center justify-between gap-2",
      )}
    >
      <PreviewCard.Root>
        <PreviewCard.Trigger
          href={href}
          render={
            <Source
              variant="ghost"
              className="min-w-0 justify-start text-[var(--ds-link)] hover:text-[var(--ds-link)] hover:underline hover:decoration-dashed data-popup-open:underline data-popup-open:decoration-dashed"
            />
          }
        >
          <Globe aria-hidden />
          <span className="wrap-anywhere">{title}</span>
        </PreviewCard.Trigger>
        <PreviewCard.Portal>
          <PreviewCard.Positioner
            side="bottom"
            align="start"
            sideOffset={4}
            className="z-50"
          >
            <PreviewCard.Popup
              className={cn(
                styles.copyGroup,
                "flex w-max max-w-[min(30rem,calc(100vw-24px))] items-center gap-2 rounded-lg border bg-[var(--ds-surface-overlay)] p-2 text-xs shadow-[var(--ds-shadow-overlay)]",
              )}
            >
              <Globe
                className="size-4 shrink-0 text-muted-foreground"
                aria-hidden
              />
              <span className="min-w-0 flex-1 wrap-anywhere text-muted-foreground">
                {href}
              </span>
              <CopyWebText text={href} subject="网址" />
              <Source
                href={href}
                variant="ghost"
                className="shrink-0 text-foreground hover:text-[var(--ds-link)] hover:underline hover:decoration-dashed"
              >
                打开 <ExternalLink aria-hidden />
              </Source>
            </PreviewCard.Popup>
          </PreviewCard.Positioner>
        </PreviewCard.Portal>
      </PreviewCard.Root>
      <CopyWebText text={href} subject="网址" />
    </div>
  );
}

function WebSources({
  sources,
}: {
  sources: ReadonlyArray<{ title: string; url: string }>;
}) {
  if (!sources.length)
    return <p className="text-xs text-muted-foreground">没有找到匹配结果</p>;
  return (
    <div
      role="region"
      aria-label="搜索来源"
      tabIndex={0}
      className={scrollRegion}
    >
      <ul>
        {sources.map(({ title, url }, index) => {
          const href = safeWebUrl(url);
          return (
            <li
              key={url + index}
              className={cn(
                styles.copyGroup,
                "grid grid-cols-[minmax(0,1fr)_auto] items-center gap-1",
              )}
            >
              {href ? (
                <Source
                  href={href}
                  variant="ghost"
                  aria-label={title}
                  className="grid min-w-0 grid-cols-[auto_minmax(0,3fr)_minmax(0,5fr)] justify-start gap-2 font-normal"
                >
                  <Globe aria-hidden />
                  <SourceText>{title}</SourceText>
                  <SourceText className="text-code">{url}</SourceText>
                </Source>
              ) : (
                <span className="truncate px-2 py-1 text-xs">{title}</span>
              )}
              {href && <CopyWebText text={href} subject="网址" />}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function readFormat(url: string, content: string, start: number) {
  const path = URL.parse(url)?.pathname.toLowerCase();
  if (path?.endsWith(".json")) return "JSON";
  if (path?.endsWith(".txt")) return "纯文本";
  // The provider can return a site's embedded configuration instead of its
  // body. Only match the observed configuration envelope at the start.
  if (start === 0 && /^\s*\{\s*"docsConfig"\s*:/.test(content))
    return undefined;
  if (/^\s*[\[{]/.test(content)) {
    try {
      JSON.parse(content);
      return "JSON";
    } catch {
      // Brackets are also common in ordinary Markdown.
    }
  }
  return "Markdown";
}

export const WebReadToolUI: ToolCallMessagePartComponent = (part) => {
  const failed = part.isError || part.status.type === "incomplete";
  const result =
    !failed && part.status.type === "complete"
      ? parseWebReadArtifact(part.artifact)?.result
      : undefined;

  const body = result?.operation === "fetch" ? result : undefined;
  const format = body && readFormat(body.url, body.content, body.start_char);
  const partial = body && (body.start_char > 0 || body.next_start_char != null);
  return (
    <ToolCallFrame
      part={part}
      resultLabel={
        result?.operation === "search" && result.results.length
          ? result.results.length + " 条来源"
          : undefined
      }
    >
      {failed ? (
        <></>
      ) : !result ? (
        <>
          <p className="text-xs text-muted-foreground">
            {part.status.type === "running"
              ? part.toolName === "web_search"
                ? "正在查找匹配的网页…"
                : "正在读取网页…"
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
      ) : result.operation === "search" ? (
        <WebSources sources={result.results} />
      ) : (
        body && (
          <div className="flex min-w-0 flex-col gap-2">
            <ReadSource title={body.title} url={body.url} />
            {!format ? (
              <p className="text-xs text-muted-foreground">
                未提取到可读正文，可以打开原网页查看。
              </p>
            ) : !body.content ? (
              <p className="text-xs text-muted-foreground">已到正文末尾</p>
            ) : (
              <>
                <section
                  className={cn(
                    styles.copyGroup,
                    "min-w-0 overflow-hidden rounded-lg border bg-muted",
                  )}
                >
                  <div className="flex items-center justify-between gap-2 px-2 py-1 text-xs text-muted-foreground">
                    <span>{format}</span>
                    <CopyWebText
                      key={body.content_sha256 + ":" + body.start_char}
                      text={body.content}
                      subject="正文"
                    />
                  </div>
                  <div
                    role="region"
                    aria-label="网页正文"
                    tabIndex={0}
                    className={cn(scrollRegion, styles.body, "px-2 pb-2")}
                  >
                    {format === "JSON" ? (
                      <SyntaxHighlighter
                        language="json"
                        code={body.content}
                        components={{
                          Pre: (props) => (
                            <pre
                              {...props}
                              className="text-code whitespace-pre"
                            />
                          ),
                          Code: (props) => <code {...props} />,
                        }}
                      />
                    ) : format === "纯文本" ? (
                      <pre className="text-code wrap-anywhere whitespace-pre-wrap">
                        {body.content}
                      </pre>
                    ) : (
                      <TextMessagePartProvider text={body.content}>
                        <MarkdownText components={evidenceComponents} />
                      </TextMessagePartProvider>
                    )}
                  </div>
                </section>
                {partial && (
                  <p className="text-xs text-muted-foreground">
                    已读取正文的一部分
                  </p>
                )}
              </>
            )}
          </div>
        )
      )}
    </ToolCallFrame>
  );
};
