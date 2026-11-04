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
        "group/toast pointer-events-auto relative w-full rounded-lg border bg-popover text-popover-foreground shadow-feedback outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
        "data-starting-style:opacity-0 data-ending-style:opacity-0 motion-reduce:transition-none transition-opacity",
        "data-[appearance=bold]:data-[type=success]:border-transparent data-[appearance=bold]:data-[type=success]:bg-[var(--ds-background-success-bold)] data-[appearance=bold]:data-[type=success]:text-[var(--ds-text-inverse)]",
        "data-[appearance=bold]:data-[type=error]:border-transparent data-[appearance=bold]:data-[type=error]:bg-[var(--ds-background-danger-bold)] data-[appearance=bold]:data-[type=error]:text-[var(--ds-text-inverse)]",
        "data-[appearance=bold]:data-[type=warning]:border-transparent data-[appearance=bold]:data-[type=warning]:bg-[var(--ds-background-warning-bold)] data-[appearance=bold]:data-[type=warning]:text-[var(--ds-text-warning-inverse)]",
        "data-[appearance=bold]:data-[type=info]:border-transparent data-[appearance=bold]:data-[type=info]:bg-[var(--ds-background-neutral-bold)] data-[appearance=bold]:data-[type=info]:text-[var(--ds-text-inverse)] data-[appearance=bold]:data-[type=loading]:border-transparent data-[appearance=bold]:data-[type=loading]:bg-[var(--ds-background-neutral-bold)] data-[appearance=bold]:data-[type=loading]:text-[var(--ds-text-inverse)]",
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
      className={cn("flex items-start gap-3 px-4 py-3", className)}
      {...props}
    />
  );
}

function ToastTitle({ className, ...props }: ToastPrimitive.Title.Props) {
  return (
    <ToastPrimitive.Title
      data-slot="toast-title"
      render={<h2 />}
      className={cn("text-sm leading-relaxed font-medium", className)}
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
        "max-h-[100px] overflow-y-auto text-sm text-muted-foreground group-data-[appearance=bold]/toast:text-inherit [overflow-wrap:anywhere]",
        className,
      )}
      {...props}
    />
  );
}

const boldActionClass =
  "group-data-[appearance=bold]/toast:bg-transparent! group-data-[appearance=bold]/toast:text-inherit! group-data-[appearance=bold]/toast:border-current! group-data-[appearance=bold]/toast:hover:underline";

function ToastAction({
  className,
  render = <Button variant="outline" size="sm" />,
  ...props
}: ToastPrimitive.Action.Props) {
  return (
    <ToastPrimitive.Action
      data-slot="toast-action"
      render={render}
      className={cn("shrink-0", boldActionClass, className)}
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
        "relative shrink-0 text-muted-foreground after:absolute after:-inset-2 after:content-[''] hover:text-foreground",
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
    icon = <OctagonXIcon className="text-destructive" aria-hidden="true" />;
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
      className="shrink-0 group-data-[appearance=bold]/toast:text-[var(--ds-icon-inverse)] group-data-[appearance=bold]/toast:group-data-[type=warning]/toast:text-[var(--ds-icon-warning-inverse)] group-data-[appearance=bold]/toast:[&_svg]:text-inherit! [&_svg]:pointer-events-none [&_svg:not([class*='size-'])]:size-4"
    >
      {icon}
    </span>
  );
}

// Optional presentation data lives on the Base UI toast itself; no parallel store.
export type FeedbackData = {
  appearance?: "default" | "bold";
  autoDismiss?: boolean;
  actions?: readonly React.ComponentProps<typeof Button>[];
};

const AUTO_DISMISS_MS = 8000;

function ToastList() {
  const { toasts, update } = ToastPrimitive.useToastManager<FeedbackData>();
  // Only tracks which timeout this adapter last applied; Base UI owns all toasts and timers.
  const managedTimeouts = React.useRef(
    new Map<string, { timeout: number; updateKey: number }>(),
  );
  const active = React.useMemo(
    () => toasts.filter((item) => item.transitionStatus !== "ending"),
    [toasts],
  );
  const groups = React.useMemo(
    () =>
      [
        active.filter((item) => item.data?.appearance !== "bold"),
        active.filter((item) => item.data?.appearance === "bold"),
      ]
        .filter((group) => group.length > 0)
        .sort((a, b) => toasts.indexOf(a[0]) - toasts.indexOf(b[0])),
    [active, toasts],
  );
  // Closing items remain rendered until Base UI finishes its exit lifecycle.
  const closing = toasts.filter((item) => item.transitionStatus === "ending");

  React.useLayoutEffect(() => {
    const activeIds = new Set(active.map((item) => item.id));
    for (const id of managedTimeouts.current.keys()) {
      if (!activeIds.has(id)) managedTimeouts.current.delete(id);
    }
    for (const item of active) {
      const isCritical = ["warning", "error", "loading"].includes(
        item.type ?? "",
      );
      const automatic =
        item.data?.autoDismiss && ["info", "success"].includes(item.type ?? "");
      const group = groups.find((items) =>
        items.some((entry) => entry.id === item.id),
      );
      let previousManaged = managedTimeouts.current.get(item.id);
      // Base UI resets updateKey for a new toast even if an old ID is reused.
      if (
        previousManaged &&
        (item.updateKey ?? 0) < previousManaged.updateKey
      ) {
        managedTimeouts.current.delete(item.id);
        previousManaged = undefined;
      }
      const desired = isCritical
        ? 0
        : automatic
          ? group?.[0]?.id === item.id
            ? AUTO_DISMISS_MS
            : 0
          : previousManaged !== undefined &&
              item.timeout === previousManaged.timeout
            ? 0
            : undefined;
      const needsUpdate = desired !== undefined && item.timeout !== desired;
      if (needsUpdate) update(item.id, { timeout: desired });
      if (automatic)
        managedTimeouts.current.set(item.id, {
          timeout: desired!,
          updateKey: (item.updateKey ?? 0) + (needsUpdate ? 1 : 0),
        });
      else managedTimeouts.current.delete(item.id);
    }
  }, [active, groups, update]);

  return (
    <>
      {groups.map((group) => (
        <div
          key={group[0].data?.appearance === "bold" ? "bold" : "default"}
          role="group"
          aria-label={
            group[0].data?.appearance === "bold" ? "状态通知" : "可关闭通知"
          }
          className="grid pb-[var(--ds-space-200)] group-data-expanded/toast-viewport:flex group-data-expanded/toast-viewport:flex-col group-data-expanded/toast-viewport:gap-[var(--ds-space-100)] group-data-expanded/toast-viewport:pb-0"
        >
          {group.map((item, index) => (
            <ToastItem key={item.id} item={item} index={index} />
          ))}
        </div>
      ))}
      {closing.map((item) => (
        <ToastItem key={item.id} item={item} index={0} />
      ))}
    </>
  );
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
  const bold = item.data?.appearance === "bold";
  const actions = item.data?.actions?.slice(0, item.actionProps ? 1 : 2) ?? [];
  return (
    <Toast
      toast={item}
      data-operation-id={item.id}
      data-stack-index={index}
      data-stack-position={
        index === 0 ? "front" : index === 1 ? "second" : "background"
      }
      className="col-start-1 row-start-1 data-[stack-position=front]:z-20 data-[stack-position=second]:z-10 data-[stack-position=second]:translate-y-[var(--ds-space-200)] data-[stack-position=background]:invisible data-expanded:data-[stack-position=background]:visible data-expanded:col-auto data-expanded:row-auto data-expanded:data-[stack-position=second]:translate-y-0"
      data-type={item.type}
      data-appearance={bold ? "bold" : "default"}
      swipeDirection={bold || index !== 0 ? [] : undefined}
    >
      <ToastContent>
        <ToastIcon type={item.type} />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <ToastTitle />
          <ToastDescription />
          {(item.actionProps || actions.length > 0) && (
            <div className="flex flex-wrap gap-2">
              <ToastAction />
              {actions.map((action, actionIndex) => (
                <Button
                  key={actionIndex}
                  variant={bold ? "outline" : "link"}
                  size="sm"
                  {...action}
                  className={cn(boldActionClass, action.className)}
                />
              ))}
            </div>
          )}
        </div>
        {!bold && index === 0 && <ToastClose />}
      </ToastContent>
    </Toast>
  );
}

function ToastHost() {
  const { toasts, update } = ToastPrimitive.useToastManager<FeedbackData>();
  const hovering = React.useRef(false);
  const focused = React.useRef(false);
  function restart() {
    if (hovering.current || focused.current) return;
    for (const item of toasts) {
      if (
        item.data?.autoDismiss &&
        item.timeout === AUTO_DISMISS_MS &&
        item.transitionStatus !== "ending"
      ) {
        update(item.id, { timeout: AUTO_DISMISS_MS });
      }
    }
  }
  return (
    <ToastPortal>
      <ToastViewport
        className="group/toast-viewport flex flex-col gap-[var(--ds-space-100)]"
        onMouseEnter={() => {
          hovering.current = true;
        }}
        onMouseLeave={() => {
          hovering.current = false;
          restart();
        }}
        onFocus={() => {
          focused.current = true;
        }}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) {
            focused.current = false;
            restart();
          }
        }}
      >
        <ToastList />
      </ToastViewport>
    </ToastPortal>
  );
}

function Toaster({
  children,
  toastManager = toast,
  timeout = 0,
  limit = Infinity,
  ...props
}: ToastPrimitive.Provider.Props) {
  return (
    <ToastProvider
      toastManager={toastManager}
      timeout={timeout}
      limit={limit}
      {...props}
    >
      {children}
      <ToastHost />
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
