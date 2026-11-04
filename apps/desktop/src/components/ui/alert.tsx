"use client";

import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";
import {
  InfoIcon,
  TriangleAlertIcon,
  OctagonXIcon,
  CircleCheckIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

const alertVariants = cva(
  "group/alert relative grid w-full gap-0.5 rounded-lg border px-2.5 py-2 text-left text-sm has-data-[slot=alert-action]:relative has-data-[slot=alert-action]:pr-18 has-[>svg]:grid-cols-[auto_1fr] has-[>svg]:gap-x-2 *:[svg]:row-span-2 *:[svg]:translate-y-0.5 *:[svg]:text-current *:[svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "bg-card text-card-foreground",
        info: "border-feedback-info-border bg-feedback-info text-feedback-info-foreground",
        success:
          "border-feedback-success-border bg-feedback-success text-feedback-success-foreground",
        warning:
          "border-feedback-warning-border bg-feedback-warning text-feedback-warning-foreground",
        error:
          "border-feedback-error-border bg-feedback-error text-feedback-error-foreground",
        destructive:
          "bg-card text-destructive *:data-[slot=alert-description]:text-destructive/90 *:[svg]:text-current",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

function Alert({
  className,
  variant,
  presentation = "section",
  ...props
}: React.ComponentProps<"div"> &
  VariantProps<typeof alertVariants> & {
    presentation?: "banner" | "inline" | "section";
  }) {
  return (
    <div
      data-slot="alert"
      data-presentation={presentation}
      role="alert"
      className={cn(
        alertVariants({ variant }),
        presentation === "banner" &&
          "rounded-none border-0 px-[var(--ds-space-200)] py-[var(--ds-space-100)]",
        presentation === "banner" &&
          variant === "warning" &&
          "bg-[var(--ds-background-warning-bold)] text-[var(--ds-text-warning-inverse)]",
        presentation === "banner" &&
          (variant === "error" || variant === "destructive") &&
          "bg-[var(--ds-background-danger-bold)] text-[var(--ds-text-inverse)]",
        presentation === "section" &&
          "rounded-[var(--ds-radius-large)] p-[var(--ds-space-200)]",
        presentation === "inline" && "w-fit border-0 bg-transparent p-0",
        className,
      )}
      {...props}
    />
  );
}

function AlertTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="alert-title"
      className={cn(
        "font-medium group-has-[>svg]/alert:col-start-2 [&_a]:underline [&_a]:underline-offset-3 [&_a]:hover:text-foreground",
        className,
      )}
      {...props}
    />
  );
}

function AlertDescription({
  className,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="alert-description"
      className={cn(
        "text-sm text-balance text-muted-foreground group-data-[presentation=banner]/alert:text-inherit! md:text-pretty [&_a]:underline [&_a]:underline-offset-3 [&_a]:hover:text-foreground [&_p:not(:last-child)]:mb-4",
        className,
      )}
      {...props}
    />
  );
}

function AlertAction({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="alert-action"
      className={cn("absolute top-2 right-2", className)}
      {...props}
    />
  );
}

/** Contextual message revealed through the existing accessible Popover owner. */
function InlineMessage({
  title,
  variant = "info",
  children,
}: {
  title: string;
  variant?: "info" | "success" | "warning" | "error";
  children: React.ReactNode;
}) {
  const triggerRef = React.useRef<HTMLButtonElement>(null);
  const Icon = {
    info: InfoIcon,
    success: CircleCheckIcon,
    warning: TriangleAlertIcon,
    error: OctagonXIcon,
  }[variant];
  const iconClass = {
    info: "text-[var(--ds-icon-information)]",
    success: "text-[var(--ds-icon-success)]",
    warning: "text-[var(--ds-icon-warning)]",
    error: "text-[var(--ds-icon-danger)]",
  }[variant];
  return (
    <Popover>
      <PopoverTrigger
        ref={triggerRef}
        render={<Button variant="ghost" size="sm" />}
      >
        <Icon aria-hidden="true" className={iconClass} />
        {title}
      </PopoverTrigger>
      <PopoverContent aria-label={title} align="start" finalFocus={triggerRef}>
        {children}
      </PopoverContent>
    </Popover>
  );
}

export { Alert, AlertTitle, AlertDescription, AlertAction, InlineMessage };
