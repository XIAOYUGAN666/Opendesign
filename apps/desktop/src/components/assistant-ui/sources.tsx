import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import type { SourceMessagePartComponent } from "@assistant-ui/react";
import { ExternalLinkIcon } from "lucide-react";

import { badgeVariants } from "@/components/assistant-ui/badge";
import { cn } from "@/lib/utils";

export const defaultFaviconUrl = (domain: string) =>
  `https://icons.duckduckgo.com/ip3/${domain}.ico`;

export const sourceVariants = badgeVariants;

export type SourceProps = React.AnchorHTMLAttributes<HTMLAnchorElement> &
  VariantProps<typeof sourceVariants>;

export function Source({
  className,
  variant = "ghost",
  size = "default",
  target = "_blank",
  rel = "noopener noreferrer",
  href,
  children,
  ...props
}: SourceProps) {
  return (
    <a
      href={href}
      target={target}
      rel={rel}
      className={cn(
        "group/source inline-flex items-center gap-1.5 no-underline transition-opacity hover:opacity-80",
        sourceVariants({ variant, size }),
        className,
      )}
      {...props}
    >
      {children}
      <ExternalLinkIcon className="size-3 shrink-0 opacity-50 transition-opacity group-hover/source:opacity-100" />
    </a>
  );
}

export type SourceIconProps = React.ImgHTMLAttributes<HTMLImageElement> & {
  url: string;
  faviconUrl?: (domain: string) => string;
};

export function SourceIcon({
  url,
  faviconUrl = defaultFaviconUrl,
  className,
  ...props
}: SourceIconProps) {
  const [error, setError] = React.useState(false);

  const domain = React.useMemo(() => {
    try {
      return new URL(url).hostname.replace(/^www\./, "");
    } catch {
      return url;
    }
  }, [url]);

  const initial = domain.charAt(0).toUpperCase() || "?";
  const iconSrc = faviconUrl(domain);

  if (error || !domain) {
    return (
      <span
        className={cn(
          "flex size-4 shrink-0 items-center justify-center rounded-xs bg-muted text-[10px] font-semibold text-muted-foreground uppercase",
          className,
        )}
      >
        {initial}
      </span>
    );
  }

  return (
    <img
      src={iconSrc}
      alt={`${domain} favicon`}
      onError={() => setError(true)}
      className={cn("size-4 shrink-0 rounded-xs object-contain", className)}
      {...props}
    />
  );
}

export type SourceTitleProps = React.HTMLAttributes<HTMLSpanElement>;

export function SourceTitle({ className, children, ...props }: SourceTitleProps) {
  return (
    <span
      className={cn("max-w-[37.5rem] truncate text-xs font-medium", className)}
      {...props}
    >
      {children}
    </span>
  );
}

const SourcesImpl: SourceMessagePartComponent = ({
  url,
  title,
  sourceType,
  ...props
}) => {
  if (sourceType !== "url" || !url) return null;

  const domain = (() => {
    try {
      return new URL(url).hostname.replace(/^www\./, "");
    } catch {
      return url;
    }
  })();

  const displayTitle = title || domain;

  return (
    <Source href={url} {...props}>
      <SourceIcon url={url} />
      <SourceTitle>{displayTitle}</SourceTitle>
    </Source>
  );
};

const Sources = SourcesImpl as typeof SourcesImpl & {
  Root: typeof Source;
  Icon: typeof SourceIcon;
  Title: typeof SourceTitle;
};

Sources.Root = Source;
Sources.Icon = SourceIcon;
Sources.Title = SourceTitle;

export { Sources };
