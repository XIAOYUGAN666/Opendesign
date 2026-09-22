"use client";

import { type ComponentProps, useMemo } from "react";
import { cn } from "@/lib/utils";
import { take } from "../utils/range";

export interface Segment {
  text: string;
  mono?: boolean;
}

const CJK_REGEX = /[\u4e00-\u9fa5\u3000-\u303f\uff00-\uffef]/;

export function tokenizeText(
  text: string,
): { word: string; hasTrailingSpace: boolean; lineBreaks?: number }[] {
  if (!text || !text.trim()) {
    return [];
  }

  const tokens: { word: string; hasTrailingSpace: boolean; lineBreaks?: number }[] = [];
  const regex =
    /([a-zA-Z0-9_\-]+)|([\u4e00-\u9fa5\u3000-\u303f\uff00-\uffef])|(\r?\n|[^\S\r\n]+)|([^\s\w\u4e00-\u9fa5])/g;
  let match: RegExpExecArray | null;
  while ((match = regex.exec(text)) !== null) {
    const raw = match[0];
    if (/^\s+$/.test(raw)) {
      if (tokens.length > 0) {
        const newlines = (raw.match(/\n/g) || []).length;
        if (newlines > 0) {
          tokens[tokens.length - 1].lineBreaks = newlines;
        } else {
          tokens[tokens.length - 1].hasTrailingSpace = true;
        }
      }
    } else {
      tokens.push({ word: raw, hasTrailingSpace: false });
    }
  }
  return tokens;
}

export function StreamingText({
  segments,
  count,
  streaming,
  className,
  ...props
}: Omit<
  ComponentProps<"p">,
  "children" | "segments" | "count" | "streaming"
> & {
  segments: Segment[];
  count: number;
  streaming: boolean;
}) {
  const words = useMemo(
    () =>
      segments.flatMap((segment) =>
        tokenizeText(segment.text).map((token) => ({
          ...token,
          mono: segment.mono ?? false,
        })),
      ),
    [segments],
  );
  const shown = take(words, count);

  if (shown.length === 0) {
    return null;
  }

  return (
    <p
      data-slot="streaming-text"
      className={cn(
        "min-h-[8.5rem] max-w-sm text-sm leading-relaxed text-pretty",
        className,
      )}
      {...props}
    >
      {shown.map(({ word, hasTrailingSpace, lineBreaks, mono: isMono }, i) => {
        const fresh = streaming && shown.length - 1 - i < 2;
        return (
          <span
            key={i}
            className="fade-in animate-in fill-mode-both duration-500 motion-reduce:animate-none"
          >
            <span
              className={cn(
                "transition-colors duration-700 motion-reduce:transition-none",
                fresh && "text-blue-500 dark:text-blue-400",
                isMono &&
                  "bg-foreground/[0.06] rounded-md px-1.5 py-0.5 font-mono text-[0.85em]",
              )}
            >
              {word}
            </span>
            {hasTrailingSpace && " "}
            {lineBreaks && lineBreaks > 1 ? (
              <span className="block my-2" aria-hidden="true" />
            ) : lineBreaks === 1 ? (
              <br aria-hidden="true" />
            ) : null}
          </span>
        );
      })}
      {streaming && shown.length > 0 && (
        <span
          aria-hidden
          className="-mb-0.5 ml-0.5 inline-block h-4 w-0.5 animate-pulse rounded-full bg-blue-500 dark:bg-blue-400"
        />
      )}
    </p>
  );
}
