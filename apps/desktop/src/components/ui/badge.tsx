import { mergeProps } from "@base-ui/react/merge-props";
import { useRender } from "@base-ui/react/use-render";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "group/badge inline-flex h-[var(--ds-space-250)] w-fit shrink-0 items-center justify-center gap-[var(--ds-space-050)] overflow-hidden rounded-[var(--ds-radius-full)] border border-transparent px-[var(--ds-space-100)] py-[var(--ds-space-025)] text-xs leading-4 font-medium whitespace-nowrap transition-colors focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring has-data-[icon=inline-end]:pr-[var(--ds-space-075)] has-data-[icon=inline-start]:pl-[var(--ds-space-075)] aria-invalid:border-[var(--ds-border-danger)] aria-invalid:ring-2 aria-invalid:ring-[var(--ds-border-danger-subtle)] [&>svg]:pointer-events-none [&>svg]:size-[var(--ds-space-150)]",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground [a]:hover:bg-[var(--ds-background-brand-bold-hovered)]",
        secondary:
          "bg-secondary text-secondary-foreground [a]:hover:bg-[var(--ds-background-neutral-hovered)]",
        destructive:
          "bg-[var(--ds-background-danger)] text-[var(--ds-text-danger)] [a]:hover:bg-[var(--ds-background-danger-hovered)]",
        outline:
          "border-border text-foreground [a]:hover:bg-[var(--ds-background-neutral-hovered)] [a]:hover:text-[var(--ds-text-subtle)]",
        ghost:
          "hover:bg-[var(--ds-background-neutral-hovered)] hover:text-[var(--ds-text-subtle)]",
        link: "text-primary underline-offset-4 hover:underline",
        count:
          "min-w-[var(--ds-space-250)] bg-[var(--ds-background-neutral)] text-[var(--ds-text)] tabular-nums",
        tag: "rounded-[var(--ds-radius-small)] border-[var(--ds-border)] bg-[var(--ds-background-neutral-subtle)] text-[var(--ds-text-subtle)]",
        status: "font-bold",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

const badgeToneVariants = cva("", {
  variants: {
    tone: {
      neutral: "bg-[var(--ds-background-neutral)] text-[var(--ds-text)]",
      information:
        "bg-[var(--ds-background-information)] text-[var(--ds-text-information)]",
      success:
        "bg-[var(--ds-background-success)] text-[var(--ds-text-success)]",
      warning:
        "bg-[var(--ds-background-warning)] text-[var(--ds-text-warning)]",
      danger: "bg-[var(--ds-background-danger)] text-[var(--ds-text-danger)]",
      discovery:
        "bg-[var(--ds-background-discovery)] text-[var(--ds-text-discovery)]",
    },
  },
  defaultVariants: {
    tone: "neutral",
  },
});

type BadgeTone = NonNullable<VariantProps<typeof badgeToneVariants>["tone"]>;

function Badge({
  className,
  variant = "default",
  tone = "neutral",
  render,
  ...props
}: useRender.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & { tone?: BadgeTone }) {
  return useRender({
    defaultTagName: "span",
    props: mergeProps<"span">(
      {
        className: cn(
          badgeVariants({ variant }),
          variant === "status" && badgeToneVariants({ tone }),
          className,
        ),
      },
      props,
    ),
    render,
    state: {
      slot: "badge",
      variant,
      tone: variant === "status" ? tone : undefined,
    },
  });
}

export { Badge, badgeVariants };
