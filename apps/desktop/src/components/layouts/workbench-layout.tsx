import { type ReactNode, useEffect, useRef } from "react";
import type { PanelImperativeHandle } from "react-resizable-panels";

import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";

export interface WorkbenchLayoutProps {
  readonly main: ReactNode;
  readonly header?: ReactNode;
  readonly auxiliaryPane?: ReactNode;
  readonly bottomDock?: ReactNode;
  readonly isAuxiliaryPaneOpen?: boolean;
  readonly onAuxiliaryPaneOpenChange?: (open: boolean) => void;
}

export function WorkbenchLayout({
  main,
  header,
  auxiliaryPane,
  bottomDock,
  isAuxiliaryPaneOpen,
  onAuxiliaryPaneOpenChange,
}: WorkbenchLayoutProps) {
  const panelRef = useRef<PanelImperativeHandle>(null);
  const lastSizeRef = useRef<number>(25);

  useEffect(() => {
    const panel = panelRef.current;
    if (!panel) return;

    if (isAuxiliaryPaneOpen === false) {
      if (!panel.isCollapsed()) {
        panel.collapse();
      }
    } else if (isAuxiliaryPaneOpen === true) {
      if (panel.isCollapsed()) {
        panel.expand();
      }
    }
  }, [isAuxiliaryPaneOpen]);

  return (
    <section
      aria-label="工作区"
      className="flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
    >
      {header ? (
        <div className="min-w-0 shrink-0 border-b border-border-default">{header}</div>
      ) : null}
      <ResizablePanelGroup
        direction="horizontal"
        className="flex min-h-0 min-w-0 flex-1 overflow-hidden"
      >
        <ResizablePanel
          defaultSize={auxiliaryPane ? 75 : 100}
          className="flex min-h-0 min-w-[360px] flex-1 flex-col overflow-hidden"
        >
          <div className="min-h-0 min-w-0 flex-1 overflow-hidden">{main}</div>
          {bottomDock ? (
            <div className="min-w-0 shrink-0 border-t border-border-default">{bottomDock}</div>
          ) : null}
        </ResizablePanel>
        {auxiliaryPane ? (
          <>
            <ResizableHandle />
            <ResizablePanel
              ref={panelRef}
              collapsible
              collapsedSize={0}
              defaultSize={25}
              minSize={18}
              maxSize={45}
              onResize={(size) => {
                const percentage = typeof size === "number" ? size : size.asPercentage;
                if (percentage >= 18) {
                  lastSizeRef.current = percentage;
                }
              }}
              onCollapse={() => onAuxiliaryPaneOpenChange?.(false)}
              onExpand={() => onAuxiliaryPaneOpenChange?.(true)}
              className="min-h-0 overflow-hidden transition-[flex-basis,width] duration-300 ease-in-out"
            >
              {auxiliaryPane}
            </ResizablePanel>
          </>
        ) : null}
      </ResizablePanelGroup>
    </section>
  );
}
