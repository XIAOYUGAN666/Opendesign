import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const emptyVariants = cva(
  "flex w-full min-w-0 flex-1 flex-col items-center justify-center gap-[var(--ds-space-200)] rounded-[var(--ds-radius-xlarge)] border border-dashed border-border p-[var(--ds-space-300)] text-center text-body text-balance",
  {
    variants: {
      variant: {
        default: "",
        error:
          "border-solid border-[var(--ds-border-danger)] bg-[var(--ds-background-danger)] text-[var(--ds-text-danger)]",
        "no-match": "border-solid bg-muted text-muted-foreground",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

function Empty({
  className,
  variant = "default",
  role,
  ...props
}: React.ComponentProps<"div"> & VariantProps<typeof emptyVariants>) {
  return (
    <div
      role={
        role ??
        (variant === "error"
          ? "alert"
          : variant === "no-match"
            ? "status"
            : undefined)
      }
      data-slot="empty"
      data-state={variant}
      className={cn(emptyVariants({ variant }), className)}
      {...props}
    />
  );
}

function EmptyHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty-header"
      className={cn(
        "flex max-w-sm flex-col items-center gap-[var(--ds-space-100)]",
        className,
      )}
      {...props}
    />
  );
}

const emptyMediaVariants = cva(
  "mb-[var(--ds-space-100)] flex shrink-0 items-center justify-center [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "bg-transparent",
        icon: "flex size-[var(--ds-space-400)] shrink-0 items-center justify-center rounded-[var(--ds-radius-large)] bg-muted text-foreground [&_svg:not([class*='size-'])]:size-[var(--ds-space-200)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

function EmptyMedia({
  className,
  variant = "default",
  ...props
}: React.ComponentProps<"div"> & VariantProps<typeof emptyMediaVariants>) {
  return (
    <div
      data-slot="empty-icon"
      data-variant={variant}
      className={cn(emptyMediaVariants({ variant, className }))}
      {...props}
    />
  );
}

function EmptyTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty-title"
      className={cn(
        "min-w-0 break-words font-heading text-sm leading-5 font-bold tracking-tight",
        className,
      )}
      {...props}
    />
  );
}

function EmptyDescription({ className, ...props }: React.ComponentProps<"p">) {
  return (
    <p
      data-slot="empty-description"
      className={cn(
        "min-w-0 text-sm leading-5 text-muted-foreground [&>a]:underline [&>a]:underline-offset-4 [&>a:hover]:text-primary",
        className,
      )}
      {...props}
    />
  );
}

function EmptyContent({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="empty-content"
      className={cn(
        "flex w-full max-w-sm min-w-0 flex-col items-center gap-[var(--ds-space-150)] text-sm leading-5 text-balance",
        className,
      )}
      {...props}
    />
  );
}

export {
  Empty,
  EmptyHeader,
  EmptyTitle,
  EmptyDescription,
  EmptyContent,
  EmptyMedia,
};
