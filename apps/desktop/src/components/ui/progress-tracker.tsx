"use client";

import * as React from "react";
import { CheckIcon, CircleAlertIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type ProgressTrackerStatus =
  "complete" | "current" | "upcoming" | "error" | "disabled";
export interface ProgressTrackerStep {
  id: string;
  label: string;
  description?: React.ReactNode;
  status: ProgressTrackerStatus;
}
export interface ProgressTrackerProps {
  steps: readonly ProgressTrackerStep[];
  onStepSelect?: (id: string) => void;
  label?: string;
}
const statusLabels: Record<ProgressTrackerStatus, string> = {
  complete: "已完成",
  current: "当前步骤",
  upcoming: "未开始",
  error: "失败",
  disabled: "不可用",
};
const statusStyles: Record<ProgressTrackerStatus, string> = {
  complete:
    "bg-[var(--ds-background-success-bold)] text-[var(--ds-text-inverse)]",
  current:
    "bg-[var(--ds-background-selected-bold)] text-[var(--ds-text-inverse)]",
  upcoming: "bg-[var(--ds-background-neutral)] text-[var(--ds-text-subtle)]",
  error: "bg-[var(--ds-background-danger-bold)] text-[var(--ds-text-inverse)]",
  disabled: "bg-[var(--ds-background-disabled)] text-[var(--ds-text-disabled)]",
};

/** Each status is supplied by the owner; position never implies a confirmed outcome. */
export function ProgressTracker({
  steps,
  onStepSelect,
  label = "阶段进度",
}: ProgressTrackerProps) {
  return (
    <ol
      data-slot="progress-tracker"
      aria-label={label}
      className="flex flex-wrap gap-[var(--ds-space-300)] text-[var(--ds-text)] [font:var(--ds-font-body)]"
    >
      {steps.map((step, index) => (
        <li
          key={step.id}
          data-status={step.status}
          aria-current={step.status === "current" ? "step" : undefined}
          className="flex min-w-0 items-start gap-[var(--ds-space-100)]"
        >
          <span
            aria-hidden="true"
            className={cn(
              "flex size-[var(--ds-space-300)] shrink-0 items-center justify-center rounded-[var(--ds-radius-full)] [&>svg]:size-[var(--ds-space-200)]",
              statusStyles[step.status],
            )}
          >
            {step.status === "complete" ? (
              <CheckIcon />
            ) : step.status === "error" ? (
              <CircleAlertIcon />
            ) : (
              index + 1
            )}
          </span>
          <div className="flex min-w-0 flex-col gap-[var(--ds-space-050)]">
            {onStepSelect ? (
              <Button
                type="button"
                variant="subtle"
                size="sm"
                disabled={step.status === "disabled"}
                onClick={() => onStepSelect(step.id)}
              >
                {step.label}
              </Button>
            ) : (
              <span className="break-words font-[number:var(--ds-font-weight-medium)]">
                {step.label}
              </span>
            )}
            <span
              className={cn(
                "[font:var(--ds-font-body-small)] text-[var(--ds-text-subtle)]",
                step.status === "error" && "text-[var(--ds-text-danger)]",
                step.status === "disabled" && "text-[var(--ds-text-disabled)]",
              )}
            >
              {statusLabels[step.status]}
            </span>
            {step.description && (
              <div className="break-words [font:var(--ds-font-body-small)] text-[var(--ds-text-subtle)]">
                {step.description}
              </div>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}
