"use client";
import { createContext, useContext, type ReactNode } from "react";
import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
type PluginRuntimeValue = ReturnType<typeof usePluginLifecycle>;
const PluginRuntimeContext = createContext<PluginRuntimeValue | null>(null);
export function useOptionalPluginRuntime() {
  return useContext(PluginRuntimeContext);
}
export function PluginRuntimeProvider({ children }: { children: ReactNode }) {
  const runtime = usePluginLifecycle();
  return (
    <PluginRuntimeContext.Provider value={runtime}>
      {children}
    </PluginRuntimeContext.Provider>
  );
}
export function usePluginRuntime() {
  const runtime = useContext(PluginRuntimeContext);
  if (!runtime)
    throw new Error(
      "usePluginRuntime must be used inside PluginRuntimeProvider",
    );
  return runtime;
}
