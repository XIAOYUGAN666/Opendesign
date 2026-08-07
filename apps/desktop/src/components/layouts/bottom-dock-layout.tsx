import type { ReactNode } from "react";

export interface BottomDockLayoutProps {
  readonly children: ReactNode;
  readonly className?: string;
}

export function BottomDockLayout({ children, className }: BottomDockLayoutProps) {
  return (
    <section
      aria-label="底部停靠区域"
      className={className ?? "min-w-0 bg-surface-canvas px-4 py-3"}
    >
      {children}
    </section>
  );
}
