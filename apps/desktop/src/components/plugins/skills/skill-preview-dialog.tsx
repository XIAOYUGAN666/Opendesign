"use client";

import type { ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Skeleton } from "@/components/ui/skeleton";
import { FileText } from "lucide-react";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";

export function SkillMarkdown({ markdown }: { readonly markdown: string }) {
  const body = markdown.replace(
    /^\uFEFF?---[ \t]*\r?\n[\s\S]*?\r?\n---[ \t]*(?:\r?\n|$)/u,
    "",
  );
  return (
    <article className="prose max-w-none break-words text-body text-foreground [--tw-prose-body:var(--ds-text)] [--tw-prose-headings:var(--ds-text)] [--tw-prose-bold:var(--ds-text)] [--tw-prose-counters:var(--ds-text-subtle)] [--tw-prose-bullets:var(--ds-icon-subtle)] [--tw-prose-hr:var(--ds-border)] [--tw-prose-quotes:var(--ds-text-subtle)] [--tw-prose-quote-borders:var(--ds-border)] [--tw-prose-captions:var(--ds-text-subtle)] [--tw-prose-code:var(--ds-text)] [--tw-prose-pre-code:var(--ds-text)] [--tw-prose-pre-bg:var(--ds-surface-sunken)] [--tw-prose-th-borders:var(--ds-border)] [--tw-prose-td-borders:var(--ds-border)] prose-headings:[font:var(--ds-font-heading-small)] prose-h1:[font:var(--ds-font-heading-large)] prose-h2:[font:var(--ds-font-heading-medium)] prose-pre:overflow-x-auto prose-pre:rounded-[var(--ds-radius-medium)] prose-pre:bg-muted prose-pre:text-foreground prose-code:break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        urlTransform={() => ""}
        components={{
          img: () => null,
          a: ({ children }) => <span>{children}</span>,
        }}
      >
        {body}
      </ReactMarkdown>
    </article>
  );
}

export function SkillPreviewDialog({
  open,
  onOpenChange,
  title,
  name,
  description,
  markdown,
  error,
  controlError,
  control,
  icon,
  additionalDetails,
  resourceName = "技能",
}: {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly title: string;
  readonly name: string;
  readonly description?: string;
  readonly markdown?: string;
  readonly error?: boolean;
  readonly controlError?: boolean;
  readonly control?: ReactNode;
  readonly icon?: typeof FileText;
  readonly additionalDetails?: ReactNode;
  readonly resourceName?: string;
}) {
  const Icon = icon ?? FileText;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        aria-describedby={undefined}
        className="flex max-h-[85vh] flex-col gap-0 overflow-hidden p-0 sm:max-w-[674px]"
      >
        <header className="flex shrink-0 items-center gap-3 px-5 py-4 pr-12">
          <Icon
            aria-hidden="true"
            className="size-10 shrink-0 rounded-[var(--ds-radius-medium)] border bg-muted p-2.5"
          />
          <DialogTitle className="min-w-0 flex-1 break-words">
            {title}
          </DialogTitle>
          {control}
        </header>
        <div className="min-h-0 overflow-y-auto px-5 pb-5 [scrollbar-gutter:stable]">
          <dl className="grid grid-cols-[5rem_minmax(0,1fr)] gap-x-4 gap-y-3 rounded-[var(--ds-radius-large)] border bg-background p-4 text-body sm:grid-cols-[7rem_minmax(0,1fr)]">
            <dt className="text-muted-foreground">名称</dt>
            <dd className="min-w-0 break-words">{name}</dd>
            {description ? (
              <>
                <dt className="text-muted-foreground">描述</dt>
                <dd className="min-w-0 whitespace-pre-wrap break-words">
                  {description}
                </dd>
              </>
            ) : null}
            {additionalDetails}
          </dl>
          {controlError ? (
            <p role="alert" className="mt-3 text-body text-destructive">
              {resourceName}操作未完成，请重试。
            </p>
          ) : null}
          <div className="pt-5">
            {error ? (
              <p role="alert">无法读取{resourceName}内容。</p>
            ) : markdown === undefined ? (
              <div
                role="status"
                aria-label={`正在加载${resourceName}内容`}
                className="space-y-3"
              >
                <Skeleton className="h-5 w-2/3" />
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-24 w-full" />
              </div>
            ) : (
              <SkillMarkdown markdown={markdown} />
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
