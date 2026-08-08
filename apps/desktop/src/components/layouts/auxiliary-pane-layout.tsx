import type { ReactNode } from "react";

export interface AuxiliaryPaneLayoutProps {
  readonly children: ReactNode;
  readonly title?: ReactNode;
  readonly toolbar?: ReactNode;
  readonly open?: boolean;
  readonly onClose?: () => void;
}

export function AuxiliaryPaneLayout({
  children,
  title = "右侧辅助面板",
  toolbar,
  open = true,
  onClose,
}: AuxiliaryPaneLayoutProps) {
  if (!open) return null;

  const accessibleName = typeof title === "string" ? title : "右侧辅助面板";

  return (
    <aside
      aria-label={accessibleName}
      className="flex h-full min-h-0 min-w-[260px] w-full flex-col border-l border-border-default bg-surface-panel overflow-hidden"
    >
      <div className="flex h-full min-h-0 flex-col w-full min-w-[260px] shrink-0 overflow-hidden">
      <div className="flex shrink-0 items-center gap-2 border-b border-border-default px-3 py-2">
        <div className="min-w-0 flex-1 truncate text-sm font-medium">
          {title}
        </div>
        {toolbar ? <div className="flex shrink-0 items-center gap-1">{toolbar}</div> : null}
        {onClose ? (
          <button
            type="button"
            aria-label="关闭辅助面板"
            className="shrink-0 rounded-md px-2 py-1 text-sm text-muted-foreground hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            onClick={onClose}
          >
            ×
          </button>
        ) : null}
      </div>
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
      </div>
    </aside>
  );
}
