"use client";

import type { ReactNode } from "react";
import { ChevronRightIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  CollapsibleRoot as Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "./collapsible-root";
import { collapsePanel, ShimmerLabel } from "./surfaces";
import { Separator } from "@/components/ui/separator";

export type RunActivityStatus =
  | "thinking"
  | "running"
  | "answering"
  | "requires-action"
  | "complete"
  | "paused"
  | "cancelled"
  | "incomplete"
  | "error";

export type RunActivityEntry = {
  id: string;
  kind: "commentary" | "tool";
  label: string;
  content: ReactNode;
};

export type RunActivityProps = {
  status: RunActivityStatus;
  statusLabel: string;
  /** Formatted from the caller's persisted run timing. */
  durationLabel?: ReactNode;
  entries: readonly RunActivityEntry[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Pending decisions and recovery controls remain outside the disclosure. */
  attention?: ReactNode;
  /** Final-answer content remains outside the disclosure. */
  children?: ReactNode;
  className?: string;
};

export function RunActivity({
  status,
  statusLabel,
  durationLabel,
  entries,
  open,
  onOpenChange,
  attention,
  children,
  className,
}: RunActivityProps) {
  const lockedOpen =
    status === "thinking" ||
    status === "running" ||
    status === "requires-action";
  const active = lockedOpen || status === "answering";
  const content = (
    <ol className="flex min-w-0 flex-col gap-3 pt-2 text-sm wrap-anywhere">
      {entries.map((entry) => (
        <li key={entry.id} data-activity-kind={entry.kind}>
          {entry.content}
        </li>
      ))}
    </ol>
  );

  const summary = (
    <span className="text-start tabular-nums">
      {status === "thinking" ? (
        <ShimmerLabel>{statusLabel}</ShimmerLabel>
      ) : (
        statusLabel
      )}
      {durationLabel != null && <> {durationLabel}</>}
    </span>
  );

  return (
    <div
      data-slot="run-activity"
      data-status={status}
      className={cn("flex min-w-0 flex-col gap-3", className)}
    >
      {lockedOpen ? (
        <div aria-busy={status === "thinking" || status === "running"}>
          <p
            data-slot="run-activity-heading"
            className="text-muted-foreground py-1 text-sm"
          >
            {summary}
          </p>
          <Separator />
          {entries.length > 0 && content}
        </div>
      ) : entries.length > 0 ? (
        <Collapsible
          open={open}
          onOpenChange={onOpenChange}
          aria-busy={status === "answering"}
        >
          <CollapsibleTrigger className="group/trigger text-muted-foreground hover:text-foreground focus-visible:ring-ring/50 flex max-w-full items-center gap-1.5 rounded-md py-1 text-sm outline-none focus-visible:ring-[length:var(--ds-border-width-focused)]">
            {summary}
            <ChevronRightIcon
              aria-hidden="true"
              className="size-3.5 shrink-0 transition-transform duration-200 group-data-open/trigger:rotate-90 group-data-panel-open/trigger:rotate-90 motion-reduce:transition-none"
            />
          </CollapsibleTrigger>
          <Separator />
          <CollapsibleContent className={cn(collapsePanel, "peer")}>
            {content}
          </CollapsibleContent>
        </Collapsible>
      ) : (
        <div>
          <p className="text-muted-foreground py-1 text-sm">{summary}</p>
          <Separator />
        </div>
      )}
      {/* Announce the settled duration without announcing streaming timer ticks. */}
      <span role="status" aria-atomic="true" className="sr-only">
        {statusLabel}
        {!active && durationLabel != null && <> {durationLabel}</>}
      </span>
      {attention}
      {children}
    </div>
  );
}
