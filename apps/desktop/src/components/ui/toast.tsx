"use client";

import * as React from "react";
import { Toast as ToastPrimitive } from "@base-ui/react/toast";
import { cn } from "@/lib/utils";

import { Button } from "@/components/ui/button";
import {
  XIcon,
  ChevronDownIcon,
  CircleCheckIcon,
  InfoIcon,
  TriangleAlertIcon,
  OctagonXIcon,
  Loader2Icon,
} from "lucide-react";

const DEFAULT_TOAST_TIMEOUT = 5000;

function createToastManager() {
  const manager = ToastPrimitive.createToastManager<FeedbackData>();
  return Object.assign(manager, {
    addToGroup: (options: Omit<Parameters<typeof manager.add>[0], "timeout">) =>
      manager.add({ ...options, timeout: 0 }),
  });
}

const toast = createToastManager();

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
      className={cn(
        "group/toast pointer-events-auto absolute top-0 right-0 z-[calc(1000-var(--toast-index))] w-full origin-top rounded-(--ds-radius-large) border border-(--ds-border) bg-(--ds-surface-overlay) text-(--ds-text) shadow-feedback outline-none select-none focus-visible:ring-3 focus-visible:ring-ring/50",
        "data-bold:border-transparent data-bold:text-(--ds-text-inverse) data-[appearance=info]:bg-(--ds-background-neutral-bold) data-[appearance=success]:bg-(--ds-background-success-bold) data-[appearance=warning]:bg-(--ds-background-warning-bold) data-[appearance=warning]:text-(--ds-text-warning-inverse) data-[appearance=error]:bg-(--ds-background-danger-bold)",
        "[--gap:var(--ds-space-150)] [--height:var(--toast-frontmost-height,var(--toast-height))] [--peek:var(--ds-space-075)] [--scale:calc(max(0,1-var(--toast-index)*0.04))] [--offset-y:calc(var(--toast-index)*var(--peek)+(1-var(--scale))*var(--height))] [--slide-x:0px] [--slide-y:0px]",
        "h-(--height) [transform:translate3d(calc(var(--toast-swipe-movement-x)+var(--slide-x)),calc(var(--toast-swipe-movement-y)+var(--offset-y)+var(--slide-y)),0)_scale(var(--scale))]",
        "transition-[transform,opacity] duration-(--ds-duration-medium) ease-(--ds-easing-out-practical) data-ending-style:duration-(--ds-duration-short) data-ending-style:ease-(--ds-easing-in-practical) data-swiping:transition-none motion-reduce:transition-none",
        "after:absolute after:bottom-full after:left-0 after:h-[calc(var(--gap)+1px)] after:w-full after:content-['']",
        "data-expanded:h-(--toast-height) data-expanded:[--scale:1] data-expanded:[--offset-y:calc(var(--toast-offset-y)+var(--toast-index)*var(--gap))]",
        "data-limited:pointer-events-none data-limited:opacity-0 data-starting-style:opacity-0 data-ending-style:pointer-events-none data-ending-style:opacity-0",
        "data-starting-style:[--slide-y:calc(-1*var(--ds-space-100))] [&[data-ending-style]:not([data-swipe-direction])]:[--slide-y:calc(-1*var(--ds-space-100))]",
        "data-ending-style:data-[swipe-direction=down]:[--slide-y:var(--ds-space-150)] data-ending-style:data-[swipe-direction=up]:[--slide-y:calc(-1*var(--ds-space-150))] data-ending-style:data-[swipe-direction=left]:[--slide-x:calc(-1*var(--ds-space-150))] data-ending-style:data-[swipe-direction=right]:[--slide-x:var(--ds-space-150)]",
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
        "flex items-start gap-[var(--ds-space-150)] overflow-hidden px-[var(--ds-space-200)] py-[var(--ds-space-150)] transition-opacity duration-(--ds-duration-short) ease-(--ds-easing-out-practical) data-behind:opacity-0 data-behind:data-expanded:opacity-100 motion-reduce:transition-none",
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
        "m-0 max-h-[100px] overflow-y-auto text-body text-(--ds-text-subtle) group-data-bold/toast:text-inherit [overflow-wrap:anywhere]",
        className,
      )}
      {...props}
    />
  );
}

function ToastAction({
  className,
  render = <Button variant="outline" size="sm" />,
  ...props
}: ToastPrimitive.Action.Props) {
  return (
    <ToastPrimitive.Action
      data-slot="toast-action"
      render={render}
      className={cn("shrink-0", className)}
      {...props}
    />
  );
}

const boldAction = "border-current! bg-transparent! text-inherit! hover:underline";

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
        "relative -my-[var(--ds-space-025)] shrink-0 text-(--ds-icon-subtle) hover:text-foreground",
        className,
      )}
      {...props}
    >
      {children ?? <XIcon aria-hidden="true" />}
    </ToastPrimitive.Close>
  );
}

const appearanceIcons = {
  normal: InfoIcon,
  success: CircleCheckIcon,
  info: InfoIcon,
  warning: TriangleAlertIcon,
  error: OctagonXIcon,
};

type ToastAppearance = keyof typeof appearanceIcons;

function getDefaultAppearance(type: string | undefined): ToastAppearance {
  switch (type) {
    case "success":
    case "info":
    case "warning":
    case "error":
      return type;
    default:
      return "normal";
  }
}

function ToastIcon({
  appearance,
  loading,
}: {
  appearance: ToastAppearance;
  loading: boolean;
}) {
  const Icon = loading ? Loader2Icon : appearanceIcons[appearance];

  return (
    <span
      data-slot="toast-icon"
      data-intent={loading ? undefined : appearance}
      className={cn(
        "flex size-[var(--ds-space-250)] shrink-0 items-center justify-center text-(--ds-icon-subtle) [&_svg]:pointer-events-none [&_svg]:size-[var(--ds-space-200)]",
        "data-[intent=success]:text-(--ds-icon-success) data-[intent=info]:text-(--ds-icon-information) data-[intent=warning]:text-(--ds-icon-warning) data-[intent=error]:text-(--ds-icon-danger) group-data-bold/toast:text-inherit!",
      )}
    >
      <Icon
        className={loading ? "animate-spin motion-reduce:animate-none" : undefined}
        aria-hidden="true"
      />
    </span>
  );
}

// Optional presentation data lives on the Base UI toast itself; no parallel store.
export type FeedbackData = {
  appearance?: ToastAppearance;
  actions?: readonly React.ComponentProps<typeof Button>[];
} & Record<string, unknown>;

function ToastList({ timeout }: { timeout: number }) {
  const { toasts } = ToastPrimitive.useToastManager<FeedbackData>();
  return toasts.map((item, index) => (
    <ToastItem key={item.id} item={item} index={index} timeout={timeout} />
  ));
}

function ToastItem({
  item,
  index,
  timeout,
}: {
  item: ReturnType<
    typeof ToastPrimitive.useToastManager<FeedbackData>
  >["toasts"][number];
  index: number;
  timeout: number;
}) {
  const actions = item.data?.actions?.slice(0, item.actionProps ? 1 : 2) ?? [];
  const loading = item.type === "loading";
  const appearance = loading
    ? "normal"
    : (item.data?.appearance ?? getDefaultAppearance(item.type));
  const bold = appearance !== "normal";
  const persistent = (item.timeout ?? timeout) <= 0;
  const [expanded, setExpanded] = React.useState(false);
  const detailsId = React.useId();
  const showDismissAction = bold && persistent;
  const hasActions = !!item.actionProps || actions.length > 0 || showDismissAction;
  const hasDetails = item.description != null || hasActions;
  const collapsible = bold && item.title != null && hasDetails;
  const showDetails = !collapsible || expanded;
  return (
    <Toast
      toast={item}
      data-operation-id={item.id}
      data-stack-index={index}
      data-stack-position={
        index === 0 ? "front" : index === 1 ? "second" : "background"
      }
      data-type={item.type}
      data-appearance={appearance}
      data-bold={bold || undefined}
      data-toast-state={loading ? "loading" : undefined}
      data-toast-mode={
        loading ? undefined : persistent ? "group" : "auto-dismiss"
      }
    >
      <ToastContent>
        <ToastIcon
          appearance={bold ? appearance : getDefaultAppearance(item.type)}
          loading={loading}
        />
        <div className="flex min-w-0 flex-1 flex-col gap-[var(--ds-space-050)]">
          <ToastTitle />
          {hasDetails && (
            <div id={detailsId} hidden={!showDetails} className="space-y-2">
              {showDetails && item.description != null && <ToastDescription />}
              {hasActions && (
                <div className="flex flex-wrap gap-2">
                  {item.actionProps && (
                    <ToastAction
                      render={<Button variant={bold ? "outline" : "link"} size="sm" />}
                      className={bold ? boldAction : "px-0"}
                    />
                  )}
                  {actions.map((action, actionIndex) => (
                    <Button
                      key={actionIndex}
                      variant={bold ? "outline" : "link"}
                      size="sm"
                      {...action}
                      className={cn(bold ? boldAction : "px-0", action.className)}
                    />
                  ))}
                  {showDismissAction && (
                    <ToastPrimitive.Close render={<Button variant="outline" size="sm" className={boldAction} />}>
                      关闭
                    </ToastPrimitive.Close>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
        {collapsible ? (
          <Button
            variant="ghost"
            size="icon-sm"
            className="-my-[var(--ds-space-025)] text-inherit! hover:bg-current/10 aria-expanded:border-transparent! aria-expanded:bg-transparent!"
            aria-expanded={expanded}
            aria-controls={detailsId}
            aria-label={expanded ? "收起通知" : "展开通知"}
            onClick={() => setExpanded(!expanded)}
          >
            <ChevronDownIcon
              className={cn(
                "transition-transform duration-(--ds-duration-short) ease-(--ds-easing-out-practical) motion-reduce:transition-none",
                expanded && "rotate-180",
              )}
              aria-hidden="true"
            />
          </Button>
        ) : (
          !showDismissAction && (
            <ToastClose
              className={bold ? "text-inherit! hover:bg-current/10" : undefined}
            />
          )
        )}
      </ToastContent>
    </Toast>
  );
}

function Toaster({
  children,
  toastManager = toast,
  timeout = DEFAULT_TOAST_TIMEOUT,
  ...props
}: ToastPrimitive.Provider.Props) {
  return (
    <ToastProvider toastManager={toastManager} timeout={timeout} {...props}>
      {children}
      <ToastPortal>
        <ToastViewport>
          <ToastList timeout={timeout} />
        </ToastViewport>
      </ToastPortal>
    </ToastProvider>
  );
}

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
