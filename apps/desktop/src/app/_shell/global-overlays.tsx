import type { PropsWithChildren } from "react";

/**
 * Explicit application overlay composition root. Product overlays are mounted
 * here by their owner; this component does not interpret model-provided names.
 */
export function GlobalOverlays({ children }: PropsWithChildren) {
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed inset-0 z-50"
      data-slot="global-overlays"
      data-testid="global-overlays"
    >
      {children}
    </div>
  );
}
