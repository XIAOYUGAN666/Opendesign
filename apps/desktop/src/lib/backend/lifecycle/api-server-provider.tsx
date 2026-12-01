"use client";

import {
  createContext,
  useContext,
  type PropsWithChildren,
  type ReactNode,
} from "react";

import {
  useApiServerLifecycle,
  type UseApiServerLifecycleResult,
} from "@/lib/backend/lifecycle/use-api-server-lifecycle";

export type ApiServerRuntimeContextValue = UseApiServerLifecycleResult;

const ApiServerRuntimeContext = createContext<
  ApiServerRuntimeContextValue | undefined
>(undefined);

export function ApiServerProvider({ children }: PropsWithChildren): ReactNode {
  const runtime = useApiServerLifecycle();
  return (
    <ApiServerRuntimeContext.Provider value={runtime}>
      {children}
    </ApiServerRuntimeContext.Provider>
  );
}

export function useApiServerRuntime(): ApiServerRuntimeContextValue {
  const runtime = useContext(ApiServerRuntimeContext);
  if (!runtime) {
    throw new Error(
      "useApiServerRuntime must be used within ApiServerProvider",
    );
  }
  return runtime;
}
