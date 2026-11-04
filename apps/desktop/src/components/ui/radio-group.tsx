"use client";

import { Radio as RadioPrimitive } from "@base-ui/react/radio";
import { RadioGroup as RadioGroupPrimitive } from "@base-ui/react/radio-group";
import { cn } from "@/lib/utils";

function RadioGroup({ className, ...props }: RadioGroupPrimitive.Props) {
  return (
    <RadioGroupPrimitive
      data-slot="radio-group"
      className={cn("grid w-full gap-[var(--ds-space-100)]", className)}
      {...props}
    />
  );
}

function RadioGroupItem({ className, ...props }: RadioPrimitive.Root.Props) {
  return (
    <RadioPrimitive.Root
      data-slot="radio-group-item"
      className={cn(
        "group/radio-group-item peer relative flex size-[var(--ds-space-200)] shrink-0 items-center justify-center rounded-[var(--ds-radius-full)] border border-[var(--ds-border-input)] bg-[var(--ds-background-input)] text-[var(--ds-icon-inverse)] [transition:var(--ds-input-selection)] outline-none hover:bg-[var(--ds-background-input-hovered)] active:bg-[var(--ds-background-input-pressed)] after:absolute after:-inset-[var(--ds-space-050)] focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-offset-2 focus-visible:outline-[var(--ds-border-focused)] data-checked:border-[var(--ds-background-selected-bold)] data-checked:bg-[var(--ds-background-selected-bold)] data-checked:hover:border-[var(--ds-background-selected-bold-hovered)] data-checked:hover:bg-[var(--ds-background-selected-bold-hovered)] data-checked:active:border-[var(--ds-border-input)] data-checked:active:bg-[var(--ds-background-selected-bold-pressed)] aria-invalid:border-[var(--ds-icon-danger)]! data-disabled:cursor-not-allowed data-disabled:border-[var(--ds-border-disabled)]! data-disabled:bg-[var(--ds-background-disabled)]! data-disabled:text-[var(--ds-icon-disabled)]! motion-reduce:transition-none",
        className,
      )}
      {...props}
    >
      <RadioPrimitive.Indicator
        data-slot="radio-group-indicator"
        className="flex items-center justify-center"
      >
        <span className="size-[var(--ds-space-100)] rounded-[var(--ds-radius-full)] bg-current" />
      </RadioPrimitive.Indicator>
    </RadioPrimitive.Root>
  );
}

export { RadioGroup, RadioGroupItem };
