import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface DesktopShellProps {
  readonly titleBar?: ReactNode;
  readonly sidebar?: ReactNode;
  readonly children: ReactNode;
  readonly ariaLabel?: string;
}

export function DesktopShell({
  titleBar,
  sidebar,
  children,
  ariaLabel = "OpenDesign AI 桌面端",
}: DesktopShellProps) {
  return (
    <main
      aria-label={ariaLabel}
      className="flex h-dvh w-screen flex-col overflow-hidden bg-surface-canvas text-content-primary"
    >
      {titleBar}
      <div className="flex min-h-0 min-w-0 flex-1 overflow-hidden">
        {sidebar ? (
          <div className="min-h-0 shrink-0 overflow-hidden">{sidebar}</div>
        ) : null}
        <div className={cn("min-h-0 min-w-0 flex-1 overflow-hidden")}>
          {children}
        </div>
      </div>
    </main>
  );
}
