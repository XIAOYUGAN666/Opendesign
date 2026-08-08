import { type ReactNode, useEffect, useRef } from "react";
import type { PanelImperativeHandle } from "react-resizable-panels";

import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";
import { cn } from "@/lib/utils";

export interface DesktopShellProps {
  readonly titleBar?: ReactNode;
  readonly sidebar?: ReactNode;
  readonly children: ReactNode;
  readonly ariaLabel?: string;
  readonly isSidebarCollapsed?: boolean;
  readonly onSidebarCollapsedChange?: (collapsed: boolean) => void;
}

export function DesktopShell({
  titleBar,
  sidebar,
  children,
  ariaLabel = "OpenDesign AI 桌面端",
  isSidebarCollapsed,
  onSidebarCollapsedChange,
}: DesktopShellProps) {
  const panelRef = useRef<PanelImperativeHandle>(null);
  const lastSizeRef = useRef<number>(20);

  useEffect(() => {
    const panel = panelRef.current;
    if (!panel) return;

    if (isSidebarCollapsed) {
      if (!panel.isCollapsed()) {
        panel.collapse();
      }
    } else {
      if (panel.isCollapsed()) {
        panel.expand();
      }
    }
  }, [isSidebarCollapsed]);

  return (
    <main
      aria-label={ariaLabel}
      className="flex h-dvh w-screen flex-col overflow-hidden bg-surface-canvas text-content-primary"
    >
      {titleBar}
      <ResizablePanelGroup
        direction="horizontal"
        className="flex min-h-0 min-w-0 flex-1 overflow-hidden"
      >
        {sidebar ? (
          <>
            <ResizablePanel
              ref={panelRef}
              collapsible
              collapsedSize={0}
              defaultSize={20}
              minSize={15}
              maxSize={35}
              onResize={(size) => {
                const percentage = typeof size === "number" ? size : size.asPercentage;
                if (percentage >= 15) {
                  lastSizeRef.current = percentage;
                }
              }}
              onCollapse={() => onSidebarCollapsedChange?.(true)}
              onExpand={() => onSidebarCollapsedChange?.(false)}
              className="min-h-0 overflow-hidden transition-[flex-basis,width] duration-300 ease-in-out"
            >
              {sidebar}
            </ResizablePanel>
            <ResizableHandle />
          </>
        ) : null}
        <ResizablePanel
          defaultSize={sidebar ? 80 : 100}
          className="min-h-0 min-w-0 flex-1 overflow-hidden"
        >
          {children}
        </ResizablePanel>
      </ResizablePanelGroup>
    </main>
  );
}
