"use client";

import {
  forwardRef,
  memo,
  useMemo,
  useCallback,
  useState,
  type ComponentProps,
} from "react";
import { Check, Copy, ExternalLink, FileTextIcon, Globe } from "lucide-react";
import { PreviewCard } from "@base-ui/react/preview-card";
import { cva, type VariantProps } from "class-variance-authority";
import {
  useAuiState,
  type SourceMessagePartComponent,
} from "@assistant-ui/react";
import { cn } from "@/lib/utils";
import { DesktopExternalLink } from "@/components/desktop-external-link";
import { Badge } from "@/components/ui/badge";
import { TooltipIconButton } from "@/components/assistant-ui/elements/tooltip-icon-button";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import { parseWebReadArtifact } from "@/features/chat/web-tool-contract";
import { hostOf, safeHref } from "@/components/assistant-ui/utils/href";

const sourceVariants = cva(
  "inline-flex items-center justify-center gap-1 rounded-md text-xs font-medium transition-colors motion-reduce:transition-none [&_svg]:size-3 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        outline:
          "border-input text-muted-foreground [a&]:hover:bg-accent [a&]:hover:text-accent-foreground border bg-transparent",
        secondary:
          "bg-secondary text-secondary-foreground [a&]:hover:bg-secondary/80",
        muted:
          "bg-muted text-muted-foreground [a&]:hover:bg-muted/80 [a&]:hover:text-foreground",
        ghost:
          "text-muted-foreground [a&]:hover:bg-accent [a&]:hover:text-accent-foreground bg-transparent",
        info: "bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300 [a&]:hover:bg-blue-100/80",
        warning:
          "bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-300 [a&]:hover:bg-amber-100/80",
        success:
          "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-300 [a&]:hover:bg-emerald-100/80",
        destructive:
          "bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300 [a&]:hover:bg-red-100/80",
      },
      size: {
        sm: "px-1.5 py-0.5",
        default: "px-2 py-1",
        lg: "px-2.5 py-1.5 text-sm",
      },
    },
    defaultVariants: {
      variant: "outline",
      size: "default",
    },
  },
);

const defaultFaviconUrl = (domain: string) =>
  `https://icons.duckduckgo.com/ip3/${domain}.ico`;

const SourceIcon = forwardRef<
  HTMLSpanElement,
  ComponentProps<"span"> & {
    url: string;
    iconUrl?: string | null;
    faviconUrl?: ((domain: string) => string) | undefined;
  }
>(function SourceIcon(
  { url, iconUrl, className, faviconUrl = defaultFaviconUrl, ...props },
  ref,
) {
  const domain = hostOf(url);
  const icon = iconUrl ? URL.parse(iconUrl) : null;
  // Load provider icons only from the cited site's HTTPS origin.
  const src =
    icon?.protocol === "https:" &&
    !icon.username &&
    !icon.password &&
    icon.origin === URL.parse(url)?.origin
      ? icon.href
      : domain === undefined
        ? undefined
        : faviconUrl(domain);
  const [errorSrc, setErrorSrc] = useState<string | undefined>(undefined);
  const hasError = src === undefined || errorSrc === src;
  const imageRef = useCallback(
    (el: HTMLImageElement | null) => {
      // A server-rendered image that fails before hydration never fires onError.
      if (el?.complete && el.naturalWidth === 0) setErrorSrc(src);
      if (typeof ref === "function") return ref(el);
      if (ref) ref.current = el;
    },
    [ref, src],
  );

  if (hasError) {
    return (
      <span
        ref={ref}
        data-slot="source-icon-fallback"
        className={cn(
          "inline-flex size-3 shrink-0 items-center justify-center",
          className,
        )}
        {...props}
      >
        <Globe className="size-full" aria-hidden />
      </span>
    );
  }

  return (
    <img
      data-slot="source-icon"
      src={src}
      alt=""
      referrerPolicy="no-referrer"
      className={cn("size-3 shrink-0 rounded-sm", className)}
      onError={() => setErrorSrc(src)}
      {...(props as ComponentProps<"img">)}
      ref={imageRef}
    />
  );
});

function SourceTitle({ className, ...props }: ComponentProps<"span">) {
  return (
    <span
      data-slot="source-title"
      className={cn("max-w-37.5 truncate", className)}
      {...props}
    />
  );
}

function DocumentSourceIcon({ className, ...props }: ComponentProps<"span">) {
  return (
    <span
      data-slot="source-document-icon"
      className={cn(
        "text-muted-foreground flex size-3 shrink-0 items-center justify-center",
        className,
      )}
      {...props}
    >
      <FileTextIcon className="size-3" />
    </span>
  );
}

export type SourceProps = ComponentProps<"a"> &
  VariantProps<typeof sourceVariants>;

function Source({
  className,
  variant,
  size,
  target = "_blank",
  rel = "noopener noreferrer",
  ...props
}: SourceProps) {
  return (
    <DesktopExternalLink
      data-slot="source"
      className={cn(
        sourceVariants({ variant, size }),
        "focus-visible:border-ring focus-visible:ring-ring/50 outline-none focus-visible:ring-1",
        className,
      )}
      target={target}
      rel={rel}
      {...props}
    />
  );
}

function citationKey(href: string) {
  const url = URL.parse(href);
  if (!url) return href;
  url.hash = "";
  return url.href;
}

export function SourcePreview({
  href,
  title,
  className,
}: {
  href: string;
  title?: string;
  className?: string;
}) {
  const parts = useAuiState((s) => s.message.parts);
  const { isCopied, copyToClipboard } = useCopyToClipboard();
  const metadata = useMemo(() => {
    const key = citationKey(href);
    let search;
    let fetchedTitle;
    for (const part of parts) {
      if (
        part.type !== "tool-call" ||
        part.isError ||
        (part.toolName !== "web_search" && part.toolName !== "web_fetch")
      )
        continue;
      const result = parseWebReadArtifact(part.artifact)?.result;
      if (result?.operation === "search") {
        search =
          result.results.find((item) => citationKey(item.url) === key) ??
          search;
      } else if (
        result?.operation === "fetch" &&
        citationKey(result.url) === key
      ) {
        fetchedTitle = result.title.trim() || fetchedTitle;
      }
    }
    return { search, fetchedTitle };
  }, [href, parts]);
  const url = new URL(href);
  const siteName = metadata.search?.site_name?.trim();
  const pageTitle =
    title?.trim() || metadata.fetchedTitle || metadata.search?.title.trim();
  const snippet = metadata.search?.snippet.trim();
  const label =
    pageTitle || (siteName ? siteName + " · " + url.pathname : href);
  const iconUrl = metadata.search?.site_icon;
  return (
    <PreviewCard.Root>
      <PreviewCard.Trigger
        href={href}
        render={
          <Source
            variant="ghost"
            className={cn(
              "max-w-full min-w-0 justify-start text-[var(--ds-link)] hover:text-[var(--ds-link)] hover:underline hover:decoration-dashed data-popup-open:underline data-popup-open:decoration-dashed",
              className,
            )}
          />
        }
      >
        <SourceIcon url={href} iconUrl={iconUrl} />
        <span className="min-w-0 wrap-anywhere">{label}</span>
      </PreviewCard.Trigger>
      <PreviewCard.Portal>
        <PreviewCard.Positioner
          side="bottom"
          align="start"
          sideOffset={4}
          className="z-50"
        >
          <PreviewCard.Popup
            aria-label="来源链接预览"
            data-slot="source-preview"
            className="w-[min(23rem,calc(100vw-24px))] rounded-lg border bg-[var(--ds-surface-overlay)] text-xs shadow-[var(--ds-shadow-overlay)]"
          >
            <div className="flex items-center gap-2 px-3 py-1.5">
              <SourceIcon url={href} iconUrl={iconUrl} className="size-4" />
              <span className="min-w-0 flex-1 wrap-anywhere text-muted-foreground">
                {siteName || url.hostname}
              </span>
              <TooltipIconButton
                tooltip={isCopied ? "已复制网址" : "复制网址"}
                onClick={() => copyToClipboard(href)}
              >
                {isCopied ? <Check aria-hidden /> : <Copy aria-hidden />}
              </TooltipIconButton>
              <Source
                href={href}
                variant="ghost"
                className="shrink-0 text-foreground hover:text-[var(--ds-link)] hover:underline hover:decoration-dashed"
              >
                打开 <ExternalLink aria-hidden />
              </Source>
            </div>
            <div className="grid gap-1 border-t p-3 wrap-anywhere">
              {pageTitle && (
                <strong className="font-semibold">{pageTitle}</strong>
              )}
              {snippet && (
                <div
                  role="region"
                  aria-label="短摘要"
                  tabIndex={0}
                  className="max-h-16 overflow-y-auto overscroll-contain text-muted-foreground"
                >
                  {snippet}
                </div>
              )}
              {!pageTitle && !snippet && (
                <span className="text-muted-foreground">{href}</span>
              )}
            </div>
          </PreviewCard.Popup>
        </PreviewCard.Positioner>
      </PreviewCard.Portal>
    </PreviewCard.Root>
  );
}

const SourcesImpl: SourceMessagePartComponent = (part) => {
  if (part.sourceType === "url" && part.url) {
    const href = safeHref(part.url);
    const domain = hostOf(part.url);
    const displayTitle = part.title || domain || part.url;
    const content = (
      <>
        <SourceIcon url={part.url} />
        <SourceTitle>{displayTitle}</SourceTitle>
      </>
    );

    return href ? (
      <Source href={href}>{content}</Source>
    ) : (
      <span
        data-slot="source"
        className={cn(sourceVariants(), "cursor-default")}
      >
        {content}
      </span>
    );
  }

  if (part.sourceType === "document") {
    return (
      <Badge
        variant="secondary"
        className="focus-visible:border-ring focus-visible:ring-ring/50 outline-none focus-visible:ring-1"
      >
        <span data-slot="source" className="inline-flex items-center gap-1.5">
          <DocumentSourceIcon />
          <SourceTitle>{part.title}</SourceTitle>
        </span>
      </Badge>
    );
  }

  return null;
};

const Sources = memo(SourcesImpl) as unknown as SourceMessagePartComponent & {
  Root: typeof Source;
  Icon: typeof SourceIcon;
  Title: typeof SourceTitle;
};

Sources.displayName = "Sources";
Sources.Root = Source;
Sources.Icon = SourceIcon;
Sources.Title = SourceTitle;

export { Sources, Source, SourceIcon, SourceTitle, sourceVariants };
