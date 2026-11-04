"use client";

import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";
import { codeScroll, codeSurface, mono, paper } from "./surfaces";

export type DiffKind = "context" | "added" | "removed";

export interface DiffLine {
  kind: DiffKind;
  text: string;
}

const GUTTER: Record<DiffKind, string> = {
  context: "",
  added: "+",
  removed: "−",
};

export function CodeDiff({
  filename,
  additions,
  deletions,
  lines,
  cycle,
  animate = true,
  className,
  ...props
}: Omit<
  ComponentProps<"div">,
  "children" | "filename" | "additions" | "deletions" | "lines" | "cycle"
> & {
  filename: string;
  additions: number;
  deletions: number;
  lines: readonly DiffLine[];
  cycle: number;
  animate?: boolean;
}) {
  return (
    <div
      data-slot="code-diff"
      className={cn(
        paper,
        "w-full max-w-md overflow-hidden rounded-2xl font-mono text-xs",
        className,
      )}

      {...props}
    >
      <div className="flex items-center justify-between px-4 pt-3 pb-2">
        <span className="text-[var(--ds-text)]">{filename}</span>
        <span className={cn(mono, "tabular-nums")}>
          <span className="text-[var(--ds-text-success)]">+{additions}</span>{" "}
          <span className="text-[var(--ds-text-danger)]">−{deletions}</span>
        </span>
      </div>
      <div
        data-slot="code-diff-content"
        className={cn(codeScroll, "max-h-[min(280px,35vh)] overflow-auto")}
      >
        <div className={codeSurface}>
          {lines.map((line, i) => (
            <div
              key={`${cycle}-${i}-${line.text}`}
              className={cn(
                "flex px-4 py-0.5 leading-relaxed whitespace-pre",
                animate &&
                  "fade-in animate-in fill-mode-both duration-300 motion-reduce:animate-none",
                line.kind === "context" && "text-muted-foreground",
                line.kind === "added" &&
                  "bg-[var(--ds-background-code-added-line)] text-[var(--ds-text-success)]",
                line.kind === "removed" &&
                  "bg-[var(--ds-background-code-removed-line)] text-[var(--ds-text-danger)]",
              )}
              style={animate ? { animationDelay: `${i * 60}ms` } : undefined}
            >
              <span className="w-4 shrink-0 select-none">
                {GUTTER[line.kind]}
              </span>
              <span>{line.text}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
