import type { ComponentPropsWithRef, Ref } from "react";
import { Button, buttonInteractionClasses } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAppNavigation } from "@/navigation/AppNavigation";
import { getCurrentWindow } from "@tauri-apps/api/window";
import {
  ArrowLeftIcon,
  ArrowRightIcon,
  MinusIcon,
  PanelLeftIcon,
  PanelRightIcon,
  SquareIcon,
  XIcon,
} from "lucide-react";

export type WindowTitleBarProps = {
  statusPanelAvailable: boolean;
  statusPanelOpen: boolean;
  statusPanelId: string;
  onToggleStatusPanel: () => void;
  statusPanelButtonRef: Ref<HTMLButtonElement>;
};

export function WindowTitleBar({
  statusPanelAvailable,
  statusPanelOpen,
  statusPanelId,
  onToggleStatusPanel,
  statusPanelButtonRef,
}: WindowTitleBarProps) {
  const navigation = useAppNavigation();
  const sidebarLabel = navigation.sidebarOpen ? "折叠侧栏" : "展开侧栏";
  const statusPanelLabel = statusPanelOpen
    ? "折叠任务状态栏"
    : "展开任务状态栏";
  const SidebarIcon = navigation.sidebarOpen
    ? PanelLeftIcon
    : PanelRightIcon;

  return (
    <header
      aria-label="窗口控制栏"
      data-tauri-drag-region
      className="app-titlebar flex h-10 shrink-0 items-center justify-between bg-chrome text-chrome-foreground"
    >
      <div className="flex h-full items-center px-2">
        <TitleBarButton aria-label={sidebarLabel} onClick={navigation.toggleSidebar}>
          <SidebarIcon className="size-4" />
        </TitleBarButton>
        <TitleBarButton
          aria-label="后退"
          onClick={navigation.goBack}
          disabled={!navigation.canGoBack}
        >
          <ArrowLeftIcon className="size-4" />
        </TitleBarButton>
        <TitleBarButton
          aria-label="前进"
          onClick={navigation.goForward}
          disabled={!navigation.canGoForward}
        >
          <ArrowRightIcon className="size-4" />
        </TitleBarButton>
      </div>

      <div className="flex h-full items-center">
        {statusPanelAvailable ? (
          <TitleBarButton
            ref={statusPanelButtonRef}
            aria-label={statusPanelLabel}
            aria-controls={statusPanelId}
            aria-expanded={statusPanelOpen}
            onClick={onToggleStatusPanel}
          >
            <PanelRightIcon aria-hidden="true" className="size-4" />
          </TitleBarButton>
        ) : null}
        <WindowButton aria-label="最小化" onClick={() => runWindowAction("minimize")}>
          <MinusIcon className="size-4" />
        </WindowButton>
        <WindowButton
          aria-label="最大化或还原"
          onClick={() => runWindowAction("toggleMaximize")}
        >
          <SquareIcon className="size-3.5" />
        </WindowButton>
        <WindowButton
          aria-label="关闭"
          className="hover:bg-red-500 hover:text-white"
          onClick={() => runWindowAction("close")}
        >
          <XIcon className="size-4" />
        </WindowButton>
      </div>
    </header>
  );
}

type WindowAction = "minimize" | "toggleMaximize" | "close";

function runWindowAction(action: WindowAction) {
  try {
    const appWindow = getCurrentWindow();
    const task =
      action === "minimize"
        ? appWindow.minimize()
        : action === "toggleMaximize"
          ? appWindow.toggleMaximize()
          : appWindow.close();

    void task.catch((error: unknown) => logWindowActionError(action, error));
  } catch (error) {
    logWindowActionError(action, error);
  }
}

function logWindowActionError(action: WindowAction, error: unknown) {
  if (import.meta.env.DEV) {
    console.warn(`Tauri window action "${action}" is unavailable.`, error);
  }
}

function TitleBarButton({
  className,
  ...props
}: ComponentPropsWithRef<typeof Button>) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      className={cn("size-8 rounded-md text-muted-foreground", className)}
      {...props}
    />
  );
}

function WindowButton({
  className,
  ...props
}: ComponentPropsWithRef<"button">) {
  return (
    <button
      type="button"
      className={cn(
        buttonInteractionClasses,
        "flex h-10 w-12 items-center justify-center text-muted-foreground hover:bg-muted hover:text-foreground disabled:pointer-events-none disabled:opacity-40",
        className,
      )}
      {...props}
    />
  );
}
