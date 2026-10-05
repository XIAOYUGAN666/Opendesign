import { createPortal } from "react-dom";
import type { ReactNode } from "react";

export function PluginActions({
  target,
  children,
}: {
  readonly target?: HTMLElement | null;
  readonly children: ReactNode;
}) {
  return target ? createPortal(children, target) : children;
}
