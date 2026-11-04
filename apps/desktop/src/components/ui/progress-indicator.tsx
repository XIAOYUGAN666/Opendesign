"use client";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface ProgressIndicatorStep {
  id: string;
  label: string;
  disabled?: boolean;
  controls?: string;
}
export interface ProgressIndicatorProps {
  steps: readonly ProgressIndicatorStep[];
  currentStepId: string;
  onStepChange?: (id: string) => void;
  label?: string;
}

/** Position in a sequence, not a percentage of work completed. */
export function ProgressIndicator({
  steps,
  currentStepId,
  onStepChange,
  label = "步骤进度",
}: ProgressIndicatorProps) {
  const items = (
    <ol className="flex flex-wrap items-center gap-[var(--ds-space-100)]">
      {steps.map((step) => (
        <li key={step.id}>
          {onStepChange ? (
            <Button
              type="button"
              variant="subtle"
              size="icon-sm"
              disabled={step.disabled}
              aria-label={step.label}
              aria-current={step.id === currentStepId ? "step" : undefined}
              aria-controls={step.controls}
              onClick={() => onStepChange(step.id)}
            >
              <span
                aria-hidden="true"
                className={cn(
                  "size-[var(--ds-space-100)] rounded-[var(--ds-radius-full)] border border-[var(--ds-border-bold)]",
                  step.id === currentStepId &&
                    "border-[var(--ds-background-selected-bold)] bg-[var(--ds-background-selected-bold)]",
                  step.disabled &&
                    "border-[var(--ds-border-disabled)] bg-[var(--ds-background-disabled)]",
                )}
              />
            </Button>
          ) : (
            <span
              aria-label={step.label}
              aria-current={step.id === currentStepId ? "step" : undefined}
              className={cn(
                "flex size-[var(--ds-space-300)] items-center justify-center",
                step.disabled && "text-[var(--ds-text-disabled)]",
              )}
            >
              <span
                aria-hidden="true"
                className={cn(
                  "size-[var(--ds-space-100)] rounded-[var(--ds-radius-full)] border border-[var(--ds-border-bold)]",
                  step.id === currentStepId &&
                    "border-[var(--ds-background-selected-bold)] bg-[var(--ds-background-selected-bold)]",
                  step.disabled &&
                    "border-[var(--ds-border-disabled)] bg-[var(--ds-background-disabled)]",
                )}
              />
              <span className="sr-only">{step.label}</span>
            </span>
          )}
        </li>
      ))}
    </ol>
  );
  return onStepChange ? (
    <nav
      data-slot="progress-indicator-steps"
      aria-label={label}
      onKeyDown={(event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key))
          return;
        const buttons = Array.from(
          event.currentTarget.querySelectorAll<HTMLButtonElement>(
            "button:not(:disabled)",
          ),
        );
        const current = buttons.indexOf(event.target as HTMLButtonElement);
        if (current < 0 || !buttons.length) return;
        event.preventDefault();
        const rtl = getComputedStyle(event.currentTarget).direction === "rtl";
        const delta = (event.key === "ArrowRight" ? 1 : -1) * (rtl ? -1 : 1);
        const next =
          event.key === "Home"
            ? 0
            : event.key === "End"
              ? buttons.length - 1
              : (current + delta + buttons.length) % buttons.length;
        buttons[next]?.focus();
      }}
    >
      {items}
    </nav>
  ) : (
    <div data-slot="progress-indicator-steps" role="group" aria-label={label}>
      {items}
    </div>
  );
}
