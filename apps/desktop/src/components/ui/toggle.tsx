"use client";

import { Toggle as TogglePrimitive } from "@base-ui/react/toggle";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";

const toggleVariants = cva(
  "group/toggle inline-flex items-center justify-center gap-[var(--ds-space-050)] rounded-[var(--ds-radius-medium)] border border-transparent text-body font-[number:var(--ds-font-weight-medium)] whitespace-nowrap text-[var(--ds-text-subtle)] [transition:var(--ds-button-hovered)] outline-none hover:bg-[var(--ds-background-neutral-subtle-hovered)] active:bg-[var(--ds-background-neutral-subtle-pressed)] active:[transition:var(--ds-button-pressed)] motion-reduce:transition-none focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-offset-2 focus-visible:outline-[var(--ds-border-focused)] aria-invalid:border-[var(--ds-border-danger)] aria-pressed:border-[var(--ds-border-selected)] aria-pressed:bg-[var(--ds-background-selected)] aria-pressed:text-[var(--ds-text-selected)] aria-pressed:hover:bg-[var(--ds-background-selected-hovered)] aria-pressed:active:bg-[var(--ds-background-selected-pressed)] disabled:pointer-events-none disabled:border-[var(--ds-border-disabled)]! disabled:bg-[var(--ds-background-disabled)]! disabled:text-[var(--ds-text-disabled)]! [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-[var(--ds-space-200)]",
  {
    variants: {
      variant: {
        default: "bg-transparent",
        outline: "border-[var(--ds-border)] bg-transparent",
      },
      size: {
        default:
          "h-[var(--ds-space-400)] min-w-[var(--ds-space-400)] px-[var(--ds-space-150)]",
        sm: "h-[var(--ds-space-300)] min-w-[var(--ds-space-300)] rounded-[var(--ds-radius-small)] px-[var(--ds-space-100)]",
        lg: "h-[var(--ds-space-500)] min-w-[var(--ds-space-500)] px-[var(--ds-space-200)]",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

function Toggle({
  className,
  variant = "default",
  size = "default",
  ...props
}: TogglePrimitive.Props & VariantProps<typeof toggleVariants>) {
  return (
    <TogglePrimitive
      data-slot="toggle"
      className={cn(toggleVariants({ variant, size, className }))}
      {...props}
    />
  );
}

export { Toggle, toggleVariants };
