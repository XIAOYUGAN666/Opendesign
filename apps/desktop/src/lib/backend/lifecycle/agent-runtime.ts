"use client";

import { createContext, useContext } from "react";
import type { UseAgentServerLifecycleResult } from "./use-agent-server-lifecycle";

type AgentServerRuntimeContextValue = UseAgentServerLifecycleResult;

export const AgentServerRuntimeContext = createContext<
  AgentServerRuntimeContextValue | undefined
>(undefined);
export function useAgentServerRuntime(): AgentServerRuntimeContextValue {
  const context = useContext(AgentServerRuntimeContext);
  if (!context) {
    throw new Error(
      "useAgentServerRuntime must be used within MyAssistantProvider.",
    );
  }

  return context;
}

export function useOptionalAgentServerRuntime():
  AgentServerRuntimeContextValue | undefined {
  return useContext(AgentServerRuntimeContext);
}
