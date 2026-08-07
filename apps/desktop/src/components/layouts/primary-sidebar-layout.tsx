import { useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface PrimarySidebarLayoutProps {
  readonly children: ReactNode;
  readonly collapsed?: boolean;
  readonly onCollapsedChange?: (collapsed: boolean) => void;
}

export function PrimarySidebarLayout({
  children,
  collapsed,
  onCollapsedChange,
}: PrimarySidebarLayoutProps) {
  const [uncontrolledCollapsed, setUncontrolledCollapsed] = useState(false);
  const isCollapsed = collapsed ?? uncontrolledCollapsed;

  const handleToggle = () => {
    const nextCollapsed = !isCollapsed;
    if (collapsed === undefined) {
      setUncontrolledCollapsed(nextCollapsed);
    }
    onCollapsedChange?.(nextCollapsed);
  };

  return (
    <aside
      data-testid="primary-sidebar-layout"
      data-collapsed={isCollapsed}
      aria-label="主侧边栏"
      className={cn(
        "flex h-full min-h-0 w-72 flex-col border-r border-border-default bg-surface-panel transition-[width]",
        isCollapsed && "w-14",
      )}
    >
      <div className="flex min-h-0 flex-1 overflow-hidden">{children}</div>
      <button
        type="button"
        aria-label={isCollapsed ? "展开主侧边栏" : "折叠主侧边栏"}
        className="m-2 shrink-0 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        onClick={handleToggle}
      >
        {isCollapsed ? "展开" : "折叠"}
      </button>
    </aside>
  );
}
