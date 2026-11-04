"use client";

import { Switch as SwitchPrimitive } from "@base-ui/react/switch";
import { cn } from "@/lib/utils";

function Switch({
  className,
  size = "default",
  ...props
}: SwitchPrimitive.Root.Props & { size?: "sm" | "default" }) {
  return (
    <SwitchPrimitive.Root
      data-slot="switch"
      data-size={size}
      className={cn(
        "peer group/switch relative inline-flex shrink-0 items-center rounded-[var(--ds-radius-full)] bg-clip-content p-[var(--ds-space-025)] [transition:var(--ds-input-toggle)] outline-none after:absolute after:-inset-[var(--ds-space-050)] focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-offset-2 focus-visible:outline-[var(--ds-border-focused)] aria-invalid:outline-solid aria-invalid:outline-[length:var(--ds-border-width)] aria-invalid:outline-[var(--ds-border-danger)] data-[size=default]:h-[var(--ds-space-300)] data-[size=default]:w-[calc(var(--ds-space-500)+var(--ds-space-050))] data-[size=sm]:h-[var(--ds-space-250)] data-[size=sm]:w-[calc(var(--ds-space-400)+var(--ds-space-050))] data-checked:bg-[var(--ds-background-success-bold)] data-checked:hover:bg-[var(--ds-background-success-bold-hovered)] data-checked:active:bg-[var(--ds-background-success-bold-pressed)] data-unchecked:bg-[var(--ds-background-neutral-bold)] data-unchecked:hover:bg-[var(--ds-background-neutral-bold-hovered)] data-unchecked:active:bg-[var(--ds-background-neutral-bold-pressed)] data-disabled:cursor-not-allowed data-disabled:bg-[var(--ds-background-disabled)]! motion-reduce:transition-none",
        className,
      )}
      {...props}
    >
      <SwitchPrimitive.Thumb
        data-slot="switch-thumb"
        className="pointer-events-none ms-[var(--ds-space-025)] block rounded-[var(--ds-radius-full)] bg-[var(--ds-icon-inverse)] [transition:var(--ds-input-toggle)] group-data-[size=default]/switch:size-[var(--ds-space-200)] group-data-[size=sm]/switch:size-[var(--ds-space-150)] group-data-[size=default]/switch:data-checked:translate-x-[var(--ds-space-250)] group-data-[size=sm]/switch:data-checked:translate-x-[var(--ds-space-200)] data-unchecked:translate-x-0 group-data-disabled/switch:bg-[var(--ds-icon-disabled)] motion-reduce:transition-none"
      />
    </SwitchPrimitive.Root>
  );
}

export { Switch };
