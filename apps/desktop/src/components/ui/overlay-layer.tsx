"use client";

import { createContext, useContext } from "react";

// React context follows Base UI portals; CSS inheritance does not.
const DialogLayerContext = createContext(false);
export const DialogLayerProvider = DialogLayerContext.Provider;
export function useOverlayMenuLayer(): string {
  return useContext(DialogLayerContext)
    ? "var(--layer-dialog-menu)"
    : "var(--layer-menu)";
}
