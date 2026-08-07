import type { ReactNode } from "react";

export interface WorkbenchLayoutProps {
  readonly main: ReactNode;
  readonly header?: ReactNode;
  readonly auxiliaryPane?: ReactNode;
  readonly bottomDock?: ReactNode;
}

export function WorkbenchLayout({
  main,
  header,
  auxiliaryPane,
  bottomDock,
}: WorkbenchLayoutProps) {
  return (
    <section
      aria-label="工作区"
      className="flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
    >
      {header ? (
        <div className="min-w-0 shrink-0 border-b border-border-default">{header}</div>
      ) : null}
      <div className="flex min-h-0 min-w-0 flex-1 overflow-hidden">
        <div className="min-h-0 min-w-0 flex-1 overflow-hidden">{main}</div>
        {auxiliaryPane ? (
          <div className="min-h-0 shrink-0 overflow-hidden">
            {auxiliaryPane}
          </div>
        ) : null}
      </div>
      {bottomDock ? (
        <div className="min-w-0 shrink-0 border-t border-border-default">{bottomDock}</div>
      ) : null}
    </section>
  );
}
