import * as React from "react";
import { cn } from "@/lib/utils";

const cardSurfaceClasses = {
  default: "bg-background shadow-none ring-1 ring-border",
  sunken: "bg-muted shadow-none ring-1 ring-border",
  raised: "bg-card shadow-[var(--ds-shadow-raised)] ring-1 ring-border",
  overlay: "bg-popover shadow-[var(--ds-shadow-overlay)] ring-1 ring-border",
} as const;

function Card({
  className,
  size = "default",
  surface = "default",
  ...props
}: React.ComponentProps<"div"> & {
  size?: "default" | "sm";
  surface?: keyof typeof cardSurfaceClasses;
}) {
  return (
    <div
      data-slot="card"
      data-size={size}
      data-surface={surface}
      className={cn(
        "group/card flex min-w-0 flex-col gap-(--card-spacing) overflow-hidden rounded-[var(--ds-radius-large)] py-(--card-spacing) text-body text-card-foreground has-data-[slot=card-footer]:pb-0 has-[>img:first-child]:pt-0 [--card-spacing:var(--ds-space-200)] data-[size=sm]:[--card-spacing:var(--ds-space-150)] data-[size=sm]:has-data-[slot=card-footer]:pb-0 *:[img:first-child]:rounded-t-[var(--ds-radius-large)] *:[img:last-child]:rounded-b-[var(--ds-radius-large)]",
        cardSurfaceClasses[surface],
        className,
      )}
      {...props}
    />
  );
}

function CardHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-header"
      className={cn(
        "group/card-header @container/card-header grid min-w-0 auto-rows-min items-start gap-[var(--ds-space-050)] rounded-t-[var(--ds-radius-large)] px-(--card-spacing) has-data-[slot=card-action]:grid-cols-[minmax(0,1fr)_auto] has-data-[slot=card-description]:grid-rows-[auto_auto] [.border-b]:pb-(--card-spacing)",
        className,
      )}
      {...props}
    />
  );
}

function CardTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-title"
      className={cn(
        "min-w-0 break-words font-heading text-base leading-5 font-bold group-data-[size=sm]/card:text-sm",
        className,
      )}
      {...props}
    />
  );
}

function CardDescription({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-description"
      className={cn(
        "min-w-0 text-sm leading-5 text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}

function CardAction({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-action"
      className={cn(
        "col-start-2 row-span-2 row-start-1 flex min-w-0 shrink-0 items-center gap-[var(--ds-space-050)] self-start justify-self-end",
        className,
      )}
      {...props}
    />
  );
}

function CardContent({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-content"
      className={cn("px-(--card-spacing)", className)}
      {...props}
    />
  );
}

function CardFooter({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-footer"
      className={cn(
        "flex items-center rounded-b-[var(--ds-radius-large)] border-t bg-muted p-(--card-spacing)",
        className,
      )}
      {...props}
    />
  );
}

export {
  Card,
  CardHeader,
  CardFooter,
  CardTitle,
  CardAction,
  CardDescription,
  CardContent,
};
