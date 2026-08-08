import { useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface PrimarySidebarLayoutProps {
  readonly children: ReactNode;
  readonly header?: ReactNode;
  readonly footer?: ReactNode;
  readonly collapsed?: boolean;
  readonly onCollapsedChange?: (collapsed: boolean) => void;
}

export function PrimarySidebarLayout({
  children,
  header,
  footer,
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
      className="flex h-full min-h-0 w-full min-w-[220px] flex-col border-r border-border-default bg-surface-panel overflow-hidden"
    >
      <div className="flex h-full min-h-0 flex-col w-full min-w-[220px] shrink-0 overflow-hidden">
        {header && <div className="shrink-0">{header}</div>}
        <div className="flex-1 min-h-0 overflow-hidden flex flex-col">{children}</div>
        {footer && <div className="shrink-0">{footer}</div>}
      </div>
    </aside>
  );
}
