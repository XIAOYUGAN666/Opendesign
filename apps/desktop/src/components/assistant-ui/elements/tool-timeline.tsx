"use client";

// Local seam: optional stable step IDs and renderStep preserve the registry default path.
import { Fragment, type ReactNode } from "react";
import { ChevronRightIcon, type LucideIcon } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import { collapsePanel, ShimmerLabel, SwapLabel } from "./surfaces";
import { take } from "../utils/range";

export interface TimelineStep {
  id?: string;
  verb: string;
  chip: string;
  icon: LucideIcon;
}

export interface TimelineStat {
  file: string;
  added?: number;
  removed?: number;
}

export interface ToolTimelineStepContext {
  step: TimelineStep;
  index: number;
  active: boolean;
}

export interface ToolTimelineProps {
  steps: readonly TimelineStep[];
  visibleSteps: number;
  streaming: boolean;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  restingLabel: string;
  activeLabel: string;
  stats: TimelineStat[];
  renderStep?: (context: ToolTimelineStepContext) => ReactNode;
  className?: string;
}

function DefaultTimelineStep({
  step,
  active,
}: {
  step: TimelineStep;
  active: boolean;
}) {
  const Icon = step.icon;
  return (
    <div className="fade-in slide-in-from-bottom-1 animate-in fill-mode-both text-foreground/55 flex items-center gap-2 text-[13.5px] duration-300">
      <Icon className="text-foreground/35 size-3.5 shrink-0" />
      <ShimmerLabel
        active={active}
        className="relative inline-block leading-none"
      >
        {step.verb}
      </ShimmerLabel>
      <span className="bg-foreground/[0.06] text-foreground/70 rounded-md px-1.5 py-0.5 font-mono text-[11px]">
        {step.chip}
      </span>
    </div>
  );
}

export function ToolTimeline({
  steps,
  visibleSteps,
  streaming,
  open,
  onOpenChange,
  restingLabel,
  activeLabel,
  stats,
  renderStep,
  className,
}: ToolTimelineProps) {
  return (
    <Collapsible
      data-slot="tool-timeline"
      open={open}
      onOpenChange={onOpenChange}
      className={cn("w-full mb-2", className)}
    >
      <CollapsibleTrigger className="group/trigger text-foreground/55 hover:text-foreground/90 flex w-full items-center justify-between rounded-md py-1 text-[13.5px] transition-colors outline-none cursor-pointer">
        <SwapLabel
          active={streaming ? 0 : 1}
          className="text-start tabular-nums"
        >
          <ShimmerLabel
            active={streaming}
            className="relative inline-block leading-none"
          >
            {activeLabel}
          </ShimmerLabel>
          <>{restingLabel}</>
        </SwapLabel>
        <ChevronRightIcon className="size-3.5 shrink-0 opacity-60 transition-transform duration-200 ease-[cubic-bezier(0.32,0.72,0,1)] group-data-open/trigger:rotate-90 group-data-panel-open/trigger:rotate-90 motion-reduce:transition-none" />
      </CollapsibleTrigger>
      <div data-slot="tool-timeline-divider" className="border-b border-border/40 my-1.5" />
      <CollapsibleContent className={cn(collapsePanel, "outline-none")}>
        <div className="flex w-full flex-col gap-2.5 ps-2 pt-1 pb-1">
          {take(steps, visibleSteps).map((step, index, shown) => {
            const active = streaming && index === shown.length - 1;
            const body = renderStep ? (
              renderStep({ step, index, active })
            ) : (
              <DefaultTimelineStep step={step} active={active} />
            );

            return <Fragment key={step.id ?? step.chip}>{body}</Fragment>;
          })}
          {stats.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {stats.map((stat) => (
                <span
                  key={stat.file}
                  className="bg-foreground/[0.06] text-foreground/70 inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 font-mono text-[11px]"
                >
                  <span>{stat.file}</span>
                  {stat.added !== undefined && (
                    <span className="text-emerald-600 dark:text-emerald-400">
                      +{stat.added}
                    </span>
                  )}
                  {stat.removed !== undefined && (
                    <span className="text-red-600 dark:text-red-400">
                      −{stat.removed}
                    </span>
                  )}
                </span>
              ))}
            </div>
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}
