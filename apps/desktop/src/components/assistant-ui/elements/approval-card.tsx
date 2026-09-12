"use client";

import type { ComponentProps } from "react";
import { CheckIcon, Loader2Icon, TerminalIcon, XIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { field, inkButton, paper } from "./surfaces";

export type ApprovalState = "request" | "running" | "done" | "denied";

export function ApprovalCard({
  state,
  command,
  title,
  subtitle,
  onAllowOnce,
  onAlwaysAllow,
  onDeny,
  disabled = false,
  selectedOption,
  labels,
  className,
  ...props
}: Omit<
  ComponentProps<"div">,
  | "children"
  | "state"
  | "command"
  | "title"
  | "subtitle"
  | "onAllowOnce"
  | "onAlwaysAllow"
  | "onDeny"
> & {
  state: ApprovalState;
  command: string;
  title: string;
  subtitle: string;
  onAllowOnce?: () => void;
  onAlwaysAllow?: () => void;
  onDeny?: () => void;
  disabled?: boolean;
  selectedOption?: "deny" | "once" | "always";
  labels?: { deny?: string; once?: string; always?: string };
}) {
  return (
    <div
      data-slot="approval-card"
      className={cn(
        paper,
        "flex w-full max-w-sm flex-col gap-3.5 rounded-[20px] p-4",
        className,
      )}

      {...props}
    >
      <div className="flex items-center gap-3">
        <span className="bg-foreground/[0.05] text-foreground/45 flex size-9 shrink-0 items-center justify-center rounded-xl">
          <TerminalIcon className="size-4" />
        </span>
        <div className="flex min-w-0 flex-col break-words">
          <p className="text-[13.5px] font-medium">{title}</p>
          <p className="text-foreground/45 text-xs">{subtitle}</p>
        </div>
      </div>

      <div
        className={cn(
          field,
          "text-foreground/70 rounded-xl px-3.5 py-2.5 font-mono text-xs break-words",
        )}
      >
        {command}
      </div>

      <div className="flex min-h-8 flex-wrap items-center justify-end gap-2">
        {state === "request" ? (
          <>
            {onDeny && <button
              type="button"
              disabled={disabled}
              aria-pressed={selectedOption === undefined ? undefined : selectedOption === "deny"}
              onClick={onDeny}
              className="text-foreground/55 hover:bg-foreground/[0.06] hover:text-foreground/90 min-h-8 rounded-full px-3.5 text-xs font-medium transition-[background-color,color,scale] duration-150 active:scale-[0.96] disabled:pointer-events-none disabled:opacity-50 aria-pressed:ring-2 focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none"
            >
              {labels?.deny ?? "Deny"}
            </button>}
            {onAlwaysAllow && <button
              type="button"
              disabled={disabled}
              aria-pressed={selectedOption === undefined ? undefined : selectedOption === "always"}
              onClick={onAlwaysAllow}
              className="text-foreground/55 hover:bg-foreground/[0.06] hover:text-foreground/90 min-h-8 rounded-full px-3.5 text-xs font-medium transition-[background-color,color,scale] duration-150 active:scale-[0.96] disabled:pointer-events-none disabled:opacity-50 aria-pressed:ring-2 focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none"
            >
              {labels?.always ?? "Always allow"}
            </button>}
            {onAllowOnce && <button
              type="button"
              disabled={disabled}
              aria-pressed={selectedOption === undefined ? undefined : selectedOption === "once"}
              onClick={onAllowOnce}
              className={cn(
                inkButton,
                "flex min-h-8 items-center rounded-full px-3.5 text-xs font-medium disabled:pointer-events-none disabled:opacity-50 aria-pressed:ring-2 focus-visible:ring-2 focus-visible:ring-ring",
              )}
            >
              {labels?.once ?? "Allow once"}
            </button>}
          </>
        ) : (
          <div
            key={state}
            className="fade-in animate-in text-foreground/55 flex items-center gap-2 text-xs duration-300"
          >
            {state === "running" ? (
              <>
                <Loader2Icon className="text-foreground/45 size-3.5 animate-spin" />
                Approved, running
              </>
            ) : state === "denied" ? (
              <>
                <XIcon className="text-foreground/45 size-3.5" />
                Denied
              </>
            ) : (
              <>
                <CheckIcon className="size-3.5 text-emerald-500" />
                Finished with exit 0
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
