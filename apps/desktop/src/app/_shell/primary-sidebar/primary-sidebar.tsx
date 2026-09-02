import type { ReactNode } from "react";

export type PrimarySidebarProps = {
  readonly collapsed: boolean;
  readonly header: ReactNode;
  readonly navigation: ReactNode;
  readonly content: ReactNode;
  readonly footer?: ReactNode;
};

export function PrimarySidebar({
  collapsed,
  header,
  navigation,
  content,
  footer,
}: PrimarySidebarProps) {
  return (
    <aside
      aria-label="主导航"
      className="border-sidebar-border bg-sidebar text-sidebar-foreground flex min-h-0 shrink-0 flex-col overflow-hidden border-r transition-[width] duration-200 motion-reduce:transition-none"
      role="navigation"
      style={{ width: collapsed ? "56px" : "248px" }}
    >
      <div data-slot="primary-sidebar-header">{header}</div>
      <div data-slot="primary-sidebar-navigation">{navigation}</div>
      <div className="min-h-0 flex-1" data-slot="primary-sidebar-content">
        {content}
      </div>
      {footer ? (
        <div
          data-slot="primary-sidebar-footer"
          data-testid="primary-sidebar-footer"
        >
          {footer}
        </div>
      ) : null}
    </aside>
  );
}
