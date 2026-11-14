"use client";

import * as React from "react";
import { Toast as ToastPrimitive } from "@base-ui/react/toast";
import { cn } from "@/lib/utils";

import { Button } from "@/components/ui/button";
import {
  XIcon,
  CircleCheckIcon,
  InfoIcon,
  TriangleAlertIcon,
  OctagonXIcon,
  Loader2Icon,
} from "lucide-react";

const toast = ToastPrimitive.createToastManager();
const statusTypes = new Set(["success", "info", "warning", "error", "loading"]);

function ToastProvider({ ...props }: ToastPrimitive.Provider.Props) {
  return <ToastPrimitive.Provider {...props} />;
}

function ToastPortal({ ...props }: ToastPrimitive.Portal.Props) {
  return <ToastPrimitive.Portal data-slot="toast-portal" {...props} />;
}

function ToastViewport({ className, ...props }: ToastPrimitive.Viewport.Props) {
  return (
    <ToastPrimitive.Viewport
      data-slot="toast-viewport"
      className={cn(
        "pointer-events-none fixed inset-x-[var(--ds-space-200)] top-[calc(var(--window-titlebar-height)+var(--ds-space-200))] z-(--layer-toast) mx-auto w-auto max-w-[400px] outline-none",
        className,
      )}
      {...props}
    />
  );
}

function Toast({ className, ...props }: ToastPrimitive.Root.Props) {
  return (
    <ToastPrimitive.Root
      data-slot="toast"
      data-colored={statusTypes.has(props.toast.type ?? "") || undefined}
      className={cn(
        "group/toast pointer-events-auto absolute top-0 right-0 z-[calc(1000-var(--toast-index))] w-full origin-top rounded-lg border bg-popover text-popover-foreground shadow-feedback will-change-transform outline-none select-none focus-visible:ring-3 focus-visible:ring-ring/50",
        "[--gap:var(--ds-space-150)] [--height:var(--toast-frontmost-height,var(--toast-height))] [--offset-y:calc(var(--toast-offset-y)+var(--toast-index)*var(--gap)+var(--toast-swipe-movement-y))] [--peek:var(--ds-space-150)] [--scale:calc(max(0,1-(var(--toast-index)*0.1)))] [--shrink:calc(1-var(--scale))]",
        "h-(--height) [transform:translateX(var(--toast-swipe-movement-x))_translateY(calc(var(--toast-swipe-movement-y)+(var(--toast-index)*var(--peek))+(var(--shrink)*var(--height))))_scale(var(--scale))] [transition:transform_500ms_cubic-bezier(0.22,1,0.36,1),opacity_500ms,height_150ms] motion-reduce:transition-none",
        "after:absolute after:bottom-full after:left-0 after:h-[calc(var(--gap)+1px)] after:w-full after:content-['']",
        "data-expanded:h-(--toast-height) data-expanded:[transform:translateX(var(--toast-swipe-movement-x))_translateY(var(--offset-y))]",
        "data-limited:opacity-0 data-limited:pointer-events-none data-starting-style:[transform:translateY(-150%)]",
        "[&[data-ending-style]:not([data-limited]):not([data-swipe-direction])]:[transform:translateY(-150%)]",
        "data-ending-style:data-[swipe-direction=down]:[transform:translateY(calc(var(--toast-swipe-movement-y)+150%))]",
        "data-ending-style:data-[swipe-direction=left]:[transform:translateX(calc(var(--toast-swipe-movement-x)-150%))_translateY(var(--offset-y))]",
        "data-ending-style:data-[swipe-direction=right]:[transform:translateX(calc(var(--toast-swipe-movement-x)+150%))_translateY(var(--offset-y))]",
        "data-ending-style:data-[swipe-direction=up]:[transform:translateY(calc(var(--toast-swipe-movement-y)-150%))]",
        "data-colored:border-transparent data-colored:text-[var(--ds-text-inverse)] data-colored:data-[type=warning]:text-[var(--ds-text-warning-inverse)]",
        "data-[type=success]:bg-[var(--ds-background-success-bold)] data-[type=warning]:bg-[var(--ds-background-warning-bold)] data-[type=error]:bg-[var(--ds-background-danger-bold)]",
        "data-[type=info]:bg-[var(--ds-background-neutral-bold)] data-[type=loading]:bg-[var(--ds-background-neutral-bold)]",
        className,
      )}
      {...props}
    />
  );
}

function ToastContent({ className, ...props }: ToastPrimitive.Content.Props) {
  return (
    <ToastPrimitive.Content
      data-slot="toast-content"
      className={cn(
        // Base UI observes this element to measure the toast's natural height.
        "flex items-start gap-[var(--ds-space-150)] overflow-hidden px-[var(--ds-space-200)] py-[var(--ds-space-150)] transition-opacity duration-250 ease-[cubic-bezier(0.22,1,0.36,1)] data-behind:opacity-0 data-behind:data-expanded:opacity-100 motion-reduce:transition-none",
        className,
      )}
      {...props}
    />
  );
}

function ToastTitle({ className, ...props }: ToastPrimitive.Title.Props) {
  return (
    <ToastPrimitive.Title
      data-slot="toast-title"
      render={<h2 />}
      className={cn(
        "m-0 text-body font-medium [overflow-wrap:anywhere]",
        className,
      )}
      {...props}
    />
  );
}

function ToastDescription({
  className,
  ...props
}: ToastPrimitive.Description.Props) {
  return (
    <ToastPrimitive.Description
      data-slot="toast-description"
      className={cn(
        "m-0 max-h-[100px] overflow-y-auto text-body text-[var(--ds-text-subtle)] group-data-colored/toast:text-inherit [overflow-wrap:anywhere]",
        className,
      )}
      {...props}
    />
  );
}

const statusActionClass =
  "group-data-colored/toast:bg-transparent! group-data-colored/toast:text-inherit! group-data-colored/toast:border-current! group-data-colored/toast:hover:underline";

function ToastAction({
  className,
  render = <Button variant="outline" size="sm" />,
  ...props
}: ToastPrimitive.Action.Props) {
  return (
    <ToastPrimitive.Action
      data-slot="toast-action"
      render={render}
      className={cn("shrink-0", statusActionClass, className)}
      {...props}
    />
  );
}

function ToastClose({
  className,
  children,
  render = <Button variant="ghost" size="icon-sm" />,
  ...props
}: ToastPrimitive.Close.Props) {
  return (
    <ToastPrimitive.Close
      data-slot="toast-close"
      aria-label="Close toast"
      render={render}
      className={cn(
        "relative -my-[var(--ds-space-025)] shrink-0 text-[var(--ds-icon-subtle)] hover:text-foreground group-data-colored/toast:text-inherit group-data-colored/toast:hover:text-inherit",
        className,
      )}
      {...props}
    >
      {children ?? <XIcon aria-hidden="true" />}
    </ToastPrimitive.Close>
  );
}

function ToastIcon({ type }: { type: string | undefined }) {
  let icon: React.ReactNode = null;

  if (type === "success") {
    icon = <CircleCheckIcon aria-hidden="true" />;
  }

  if (type === "info") {
    icon = <InfoIcon aria-hidden="true" />;
  }

  if (type === "warning") {
    icon = <TriangleAlertIcon aria-hidden="true" />;
  }

  if (type === "error") {
    icon = <OctagonXIcon aria-hidden="true" />;
  }

  if (type === "loading") {
    icon = <Loader2Icon className="animate-spin" aria-hidden="true" />;
  }

  if (!icon) {
    return null;
  }

  return (
    <span
      data-slot="toast-icon"
      className={cn(
        "flex size-[var(--ds-space-250)] shrink-0 items-center justify-center [&_svg]:pointer-events-none [&_svg]:size-[var(--ds-space-200)]",
        "group-data-colored/toast:text-[var(--ds-icon-inverse)] group-data-colored/toast:group-data-[type=warning]/toast:text-[var(--ds-icon-warning-inverse)]",
      )}
    >
      {icon}
    </span>
  );
}

// Optional presentation data lives on the Base UI toast itself; no parallel store.
export type FeedbackData = {
  actions?: readonly React.ComponentProps<typeof Button>[];
};

function ToastList() {
  const { toasts } = ToastPrimitive.useToastManager<FeedbackData>();
  return toasts.map((item, index) => (
    <ToastItem key={item.id} item={item} index={index} />
  ));
}

function ToastItem({
  item,
  index,
}: {
  item: ReturnType<
    typeof ToastPrimitive.useToastManager<FeedbackData>
  >["toasts"][number];
  index: number;
}) {
  const colored = statusTypes.has(item.type ?? "");
  const actions = item.data?.actions?.slice(0, item.actionProps ? 1 : 2) ?? [];
  return (
    <Toast
      toast={item}
      data-operation-id={item.id}
      data-stack-index={index}
      data-stack-position={
        index === 0 ? "front" : index === 1 ? "second" : "background"
      }
      data-type={item.type}
    >
      <ToastContent>
        <ToastIcon type={item.type} />
        <div className="flex min-w-0 flex-1 flex-col gap-[var(--ds-space-050)]">
          <ToastTitle />
          {item.description != null && <ToastDescription />}
          {(item.actionProps || actions.length > 0) && (
            <div className="flex flex-wrap gap-2">
              {item.actionProps && (
                <ToastAction
                  render={
                    <Button variant={colored ? "outline" : "link"} size="sm" />
                  }
                  className={colored ? undefined : "border-0 px-0"}
                />
              )}
              {actions.map((action, actionIndex) => (
                <Button
                  key={actionIndex}
                  variant={colored ? "outline" : "link"}
                  size="sm"
                  {...action}
                  className={cn(
                    statusActionClass,
                    !colored && "border-0 px-0",
                    action.className,
                  )}
                />
              ))}
            </div>
          )}
        </div>
        <ToastClose />
      </ToastContent>
    </Toast>
  );
}

function Toaster({
  children,
  toastManager = toast,
  ...props
}: ToastPrimitive.Provider.Props) {
  return (
    <ToastProvider toastManager={toastManager} {...props}>
      {children}
      <ToastPortal>
        <ToastViewport>
          <ToastList />
        </ToastViewport>
      </ToastPortal>
    </ToastProvider>
  );
}

const createToastManager = ToastPrimitive.createToastManager;
const useToastManager = ToastPrimitive.useToastManager;

export {
  Toaster,
  Toast,
  ToastAction,
  ToastClose,
  ToastContent,
  ToastDescription,
  ToastPortal,
  ToastProvider,
  ToastTitle,
  ToastViewport,
  createToastManager,
  toast,
  useToastManager,
};
