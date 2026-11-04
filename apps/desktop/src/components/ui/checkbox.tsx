"use client";

import { Checkbox as CheckboxPrimitive } from "@base-ui/react/checkbox";
import { CheckIcon, MinusIcon } from "lucide-react";
import { cn } from "@/lib/utils";

function Checkbox({
  className,
  indeterminate,
  ...props
}: CheckboxPrimitive.Root.Props) {
  return (
    <CheckboxPrimitive.Root
      data-slot="checkbox"
      indeterminate={indeterminate}
      className={cn(
        "peer relative flex size-[var(--ds-space-200)] shrink-0 items-center justify-center rounded-[var(--ds-radius-small)] border border-[var(--ds-border-input)] bg-[var(--ds-background-input)] text-[var(--ds-icon-inverse)] [transition:var(--ds-input-selection)] outline-none hover:bg-[var(--ds-background-input-hovered)] active:bg-[var(--ds-background-input-pressed)] active:border-[var(--ds-border)] after:absolute after:-inset-[var(--ds-space-050)] focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-offset-2 focus-visible:outline-[var(--ds-border-focused)] motion-reduce:transition-none data-checked:border-[var(--ds-background-selected-bold)] data-checked:bg-[var(--ds-background-selected-bold)] data-checked:hover:border-[var(--ds-background-selected-bold-hovered)] data-checked:hover:bg-[var(--ds-background-selected-bold-hovered)] data-indeterminate:border-[var(--ds-background-selected-bold)] data-indeterminate:bg-[var(--ds-background-selected-bold)] data-indeterminate:hover:border-[var(--ds-background-selected-bold-hovered)] data-indeterminate:hover:bg-[var(--ds-background-selected-bold-hovered)] data-checked:active:bg-[var(--ds-background-selected-bold-pressed)] data-indeterminate:active:bg-[var(--ds-background-selected-bold-pressed)] aria-invalid:border-[var(--ds-border-danger)]! data-disabled:cursor-not-allowed data-disabled:border-[var(--ds-background-disabled)]! data-disabled:bg-[var(--ds-background-disabled)]! data-disabled:text-[var(--ds-icon-disabled)]! forced-colors:appearance-auto forced-colors:text-[CanvasText]",
        className,
      )}
      {...props}
    >
      <CheckboxPrimitive.Indicator
        data-slot="checkbox-indicator"
        className="grid place-content-center text-current [&>svg]:size-[var(--ds-space-150)]"
      >
        {indeterminate ? (
          <MinusIcon data-slot="checkbox-mixed-icon" aria-hidden="true" />
        ) : (
          <CheckIcon aria-hidden="true" />
        )}
      </CheckboxPrimitive.Indicator>
    </CheckboxPrimitive.Root>
  );
}

export { Checkbox };
