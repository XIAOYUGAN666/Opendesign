import { useEffect, useRef, type ReactNode, type RefObject } from "react";
import { cn } from "@/lib/utils";

export const RUN_STATUS_PANEL_ID = "run-status-panel";

type RunStatusPanelProps = {
  open: boolean;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
  children: ReactNode;
};

export function RunStatusPanel({
  open,
  returnFocusRef,
  children,
}: RunStatusPanelProps) {
  const shellRef = useRef<HTMLDivElement>(null);
  const previousOpenRef = useRef(open);

  useEffect(() => {
    if (
      previousOpenRef.current &&
      !open &&
      shellRef.current?.contains(document.activeElement)
    ) {
      returnFocusRef.current?.focus();
    }
    previousOpenRef.current = open;
  }, [open, returnFocusRef]);

  return (
    <div
      ref={shellRef}
      id={RUN_STATUS_PANEL_ID}
      data-slot="run-status-panel-shell"
      data-state={open ? "open" : "closed"}
      aria-hidden={!open}
      inert={!open}
      className={cn(
        "h-full min-h-0 shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none",
        open
          ? "w-[var(--run-status-panel-width)]"
          : "pointer-events-none w-0",
      )}
    >
      <aside
        aria-label="任务状态"
        className="h-full min-h-0 w-[var(--run-status-panel-width)] overflow-y-auto bg-chrome p-3 text-chrome-foreground"
      >
        <div className="space-y-2">{children}</div>
      </aside>
    </div>
  );
}
