"use client";

import { ChevronRightIcon, WrenchIcon, type LucideIcon } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import {
  collapsePanel,
  field,
  mono,
  ShimmerLabel,
  SwapLabel,
} from "./surfaces";

export interface ToolCallProps {
  label: string;
  activeLabel: string;
  query: string;
  request: string;
  result: string;
  running: boolean;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  icon?: LucideIcon;
  className?: string;
}

export function ToolCall({
  label,
  activeLabel,
  query,
  request,
  result,
  running,
  open,
  onOpenChange,
  icon: Icon = WrenchIcon,
  className,
}: ToolCallProps) {
  return (
    <Collapsible
      data-slot="tool-call"
      open={open}
      onOpenChange={onOpenChange}
      className={cn("w-full", className)}
    >
      <CollapsibleTrigger className="group/trigger text-foreground/75 hover:text-foreground flex w-full items-center gap-2 rounded-md py-1 text-start text-[13.5px] transition-colors outline-none cursor-pointer">
        <Icon className="size-3.5 shrink-0 text-foreground/50" />
        <SwapLabel active={running ? 0 : 1} className="shrink-0 font-medium text-foreground/90">
          <ShimmerLabel
            active={running}
            className="relative inline-block leading-none"
          >
            {activeLabel}
          </ShimmerLabel>
          <>{label}</>
        </SwapLabel>
        <span
          className={cn(
            mono,
            "bg-foreground/[0.06] text-foreground/70 rounded-md px-1.5 py-0.5 shrink-0 text-[11px]",
          )}
        >
          {query}
        </span>
        <div className="flex-1" />
        <ChevronRightIcon
          className={cn(
            "size-3.5 shrink-0 text-foreground/50 transition-all duration-200",
            open
              ? "opacity-100 rotate-90"
              : "opacity-0 group-hover/trigger:opacity-100 rotate-0",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent className={cn(collapsePanel, "outline-none")}>
        <div className={cn(field, "mt-2 w-full overflow-hidden rounded-2xl text-xs")}>
          <div className="px-3.5 pt-2.5 pb-2">
            <p className={cn(mono, "text-foreground/35 mb-1")}>Request</p>
            <div className="max-h-48 overflow-y-auto text-foreground/55 font-mono break-words whitespace-pre-wrap">
              {request}
            </div>
          </div>
          <div className="bg-foreground/[0.06] mx-3.5 h-px" />
          <div className="px-3.5 pt-2 pb-2.5">
            <p className={cn(mono, "text-foreground/35 mb-1")}>Result</p>
            <div className="max-h-60 overflow-y-auto text-foreground/90 break-words whitespace-pre-wrap">
              {result}
            </div>
          </div>
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}
