import React, { useEffect, useState } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Minus, Square, Copy, X, PanelLeftClose, PanelLeftOpen } from "lucide-react";

export interface TitleBarProps {
  /** 是否显示侧边栏切换按钮 */
  showSidebarToggle?: boolean;
  /** 侧边栏是否折叠 */
  isSidebarCollapsed?: boolean;
  /** 侧边栏切换回调 */
  onSidebarToggle?: () => void;
}

export const TitleBar: React.FC<TitleBarProps> = ({
  showSidebarToggle,
  isSidebarCollapsed,
  onSidebarToggle,
}) => {
  const [isMaximized, setIsMaximized] = useState(false);
  const [isTauriEnv, setIsTauriEnv] = useState(true);

  useEffect(() => {
    let unlisten: (() => void) | undefined;

    const setupWindowListeners = async () => {
      try {
        const appWindow = getCurrentWindow();
        setIsMaximized(await appWindow.isMaximized());
        const unlistenFn = await appWindow.onResized(async () => {
          setIsMaximized(await appWindow.isMaximized());
        });
        unlisten = unlistenFn;
      } catch {
        setIsTauriEnv(false);
      }
    };

    setupWindowListeners();

    return () => {
      unlisten?.();
    };
  }, []);

  const handleMinimize = async () => {
    if (!isTauriEnv) return;
    try {
      await getCurrentWindow().minimize();
    } catch (error) {
      console.warn("Failed to minimize window:", error);
    }
  };

  const handleToggleMaximize = async () => {
    if (!isTauriEnv) return;
    try {
      const appWindow = getCurrentWindow();
      await appWindow.toggleMaximize();
      setIsMaximized(await appWindow.isMaximized());
    } catch (error) {
      console.warn("Failed to toggle maximize window:", error);
    }
  };

  const handleClose = async () => {
    if (!isTauriEnv) return;
    try {
      await getCurrentWindow().close();
    } catch (error) {
      console.warn("Failed to close window:", error);
    }
  };

  return (
    <header
      data-tauri-drag-region
      aria-label="窗口标题栏"
      className="z-50 flex h-9 w-full shrink-0 select-none items-center justify-between border-b border-border-default bg-surface-canvas px-3 text-content-primary"
    >
      <div className="flex items-center gap-2">
        {showSidebarToggle && (
          <button
            type="button"
            aria-label={isSidebarCollapsed ? "展开主侧边栏" : "折叠主侧边栏"}
            title={isSidebarCollapsed ? "展开主侧边栏" : "折叠主侧边栏"}
            onClick={onSidebarToggle}
            className="flex h-6 w-6 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
          >
            {isSidebarCollapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
        )}
      </div>

      <div data-tauri-drag-region className="h-full flex-1" />

      <div className="flex h-full items-center">
        <button
          type="button"
          aria-label="最小化"
          title="最小化"
          onClick={handleMinimize}
          className="flex h-full w-10 items-center justify-center text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
        >
          <Minus className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          aria-label={isMaximized ? "向下还原" : "最大化"}
          title={isMaximized ? "向下还原" : "最大化"}
          onClick={handleToggleMaximize}
          className="flex h-full w-10 items-center justify-center text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
        >
          {isMaximized ? (
            <Copy className="h-3 w-3 rotate-180" />
          ) : (
            <Square className="h-3 w-3" />
          )}
        </button>
        <button
          type="button"
          aria-label="关闭"
          title="关闭"
          onClick={handleClose}
          className="flex h-full w-10 items-center justify-center text-muted-foreground transition-colors hover:bg-destructive hover:text-destructive-foreground"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </header>
  );
};
