"use client";

import { createContext, useContext, type ReactNode } from "react";

import {
  usePluginLifecycle,
  type PluginOperationMap,
  type PluginLifecycleState,
  type PluginQuickActionRunner,
} from "@/hooks/use-plugin-lifecycle";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginOperationV2 } from "@/lib/plugins/generated/host-contract";

type PluginRuntimeValue = {
  readonly client: PluginHostClient;
  readonly state: PluginLifecycleState;
  readonly operations: PluginOperationMap;
  readonly quickActions: Readonly<Record<"dlubal-rfem" | "rhino", boolean>>;
  readonly refresh: (packageId?: "dlubal-rfem" | "rhino") => Promise<void>;
  readonly registerOperation: (operation: PluginOperationV2) => void;
  readonly cancelOperation: (operationId: string) => Promise<PluginOperationV2>;
  readonly runQuickAction: PluginQuickActionRunner;
};

const PluginRuntimeContext = createContext<PluginRuntimeValue | null>(null);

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
  if (!runtime) {
    throw new Error(
      "usePluginRuntime must be used inside PluginRuntimeProvider",
    );
  }
  return runtime;
}
