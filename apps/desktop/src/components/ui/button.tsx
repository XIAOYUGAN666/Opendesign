import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

// ADS appearance names are exposed alongside existing shadcn call-site names.
const primary =
  "bg-[var(--ds-background-brand-bold)] text-[var(--ds-text-inverse)] hover:bg-[var(--ds-background-brand-bold-hovered)] active:bg-[var(--ds-background-brand-bold-pressed)]";
const neutral =
  "border-[var(--ds-border)] bg-[var(--ds-background-neutral-subtle)] text-[var(--ds-text-subtle)] hover:bg-[var(--ds-background-neutral-subtle-hovered)] active:bg-[var(--ds-background-neutral-subtle-pressed)]";
const subtle =
  "bg-[var(--ds-background-neutral-subtle)] text-[var(--ds-text-subtle)] hover:bg-[var(--ds-background-neutral-subtle-hovered)] active:bg-[var(--ds-background-neutral-subtle-pressed)]";
const danger =
  "bg-[var(--ds-background-danger-bold)] text-[var(--ds-text-inverse)] hover:bg-[var(--ds-background-danger-bold-hovered)] active:bg-[var(--ds-background-danger-bold-pressed)]";

const buttonVariants = cva(
  "group/button relative inline-flex shrink-0 items-center justify-center gap-[var(--ds-space-050)] rounded-[var(--ds-radius-medium)] border border-transparent bg-clip-padding text-body font-[number:var(--ds-font-weight-medium)] whitespace-nowrap [transition:var(--ds-button-hovered)] outline-none select-none active:[transition:var(--ds-button-pressed)] motion-reduce:transition-none focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-offset-2 focus-visible:outline-[var(--ds-border-focused)] aria-invalid:border-[var(--ds-border-danger)] aria-pressed:border-[var(--ds-border-selected)] aria-pressed:bg-[var(--ds-background-selected)] aria-pressed:text-[var(--ds-text-selected)] aria-pressed:hover:bg-[var(--ds-background-selected-hovered)] aria-pressed:active:bg-[var(--ds-background-selected-pressed)] aria-expanded:border-[var(--ds-border-selected)] aria-expanded:bg-[var(--ds-background-selected)] aria-expanded:text-[var(--ds-text-selected)] aria-expanded:hover:bg-[var(--ds-background-selected-hovered)] aria-expanded:active:bg-[var(--ds-background-selected-pressed)] disabled:pointer-events-none disabled:bg-[var(--ds-background-disabled)]! disabled:text-[var(--ds-text-disabled)]! disabled:border-[var(--ds-border-disabled)]! aria-disabled:pointer-events-none aria-disabled:bg-[var(--ds-background-disabled)]! aria-disabled:text-[var(--ds-text-disabled)]! aria-disabled:border-[var(--ds-border-disabled)]! [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-[var(--ds-space-200)]",
  {
    variants: {
      variant: {
        default: primary,
        primary,
        outline: neutral,
        secondary: neutral,
        neutral,
        ghost: subtle,
        subtle,
        destructive: danger,
        danger,
        warning:
          "bg-[var(--ds-background-warning-bold)] text-[var(--ds-text-warning-inverse)] hover:bg-[var(--ds-background-warning-bold-hovered)] active:bg-[var(--ds-background-warning-bold-pressed)]",
        discovery:
          "bg-[var(--ds-background-discovery-bold)] text-[var(--ds-text-inverse)] hover:bg-[var(--ds-background-discovery-bold-hovered)] active:bg-[var(--ds-background-discovery-bold-pressed)]",
        link: "bg-[var(--ds-background-neutral-subtle)] text-[var(--ds-link)] underline-offset-4 hover:text-[var(--ds-link-pressed)] hover:underline active:text-[var(--ds-link-pressed)]",
      },
      size: {
        default:
          "h-[var(--ds-space-400)] px-[var(--ds-space-150)] has-data-[icon=inline-start]:gap-[var(--ds-space-075)] has-data-[icon=inline-end]:gap-[var(--ds-space-075)]",
        xs: "h-[var(--ds-space-300)] rounded-[var(--ds-radius-small)] px-[var(--ds-space-100)]",
        sm: "h-[var(--ds-space-300)] rounded-[var(--ds-radius-small)] px-[var(--ds-space-150)]",
        lg: "h-[var(--ds-space-500)] px-[var(--ds-space-200)]",
        icon: "size-[var(--ds-space-400)] p-0",
        "icon-xs":
          "size-[var(--ds-space-300)] rounded-[var(--ds-radius-small)] p-0",
        "icon-sm":
          "size-[var(--ds-space-300)] rounded-[var(--ds-radius-small)] p-0",
        "icon-lg": "size-[var(--ds-space-500)] p-0",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

function Button({
  className,
  variant = "default",
  size = "default",
  ...props
}: ButtonPrimitive.Props & VariantProps<typeof buttonVariants>) {
  return (
    <ButtonPrimitive
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}

export { Button, buttonVariants };
