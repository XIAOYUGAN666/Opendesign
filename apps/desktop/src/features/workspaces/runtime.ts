"use client";

import { createContext, useContext } from "react";
import type { UseApiServerLifecycleResult } from "@/lib/backend/lifecycle/use-api-server-lifecycle";
import type { UseWorkspaceCatalogResult } from "./hooks/use-workspace-catalog";
import type { WorkspaceExecutionReadinessState } from "./hooks/use-workspace-execution-readiness";
import type { WorkspacesClient } from "./workspaces-client";
import type { WorkspaceSelectionStore } from "./workspace-selection-store";

export type WorkspaceRuntimeContextValue = {
  readonly api: UseApiServerLifecycleResult;
  readonly catalog: UseWorkspaceCatalogResult;
  readonly client: WorkspacesClient | null;
  readonly selectionStore: WorkspaceSelectionStore;
};

export type WorkspaceExecutionRuntimeContextValue = {
  readonly state: WorkspaceExecutionReadinessState;
  readonly refresh: () => void;
  readonly exportChangeSet: () => Promise<void>;
  readonly abandonChangeSet: () => Promise<void>;
  readonly recoverChangeSet: () => Promise<void>;
};

export const WorkspaceRuntimeContext = createContext<
  WorkspaceRuntimeContextValue | undefined
>(undefined);
export const WorkspaceExecutionRuntimeContext = createContext<
  WorkspaceExecutionRuntimeContextValue | undefined
>(undefined);

export function useWorkspaceRuntime(): WorkspaceRuntimeContextValue {
  const context = useContext(WorkspaceRuntimeContext);
  if (!context) {
    throw new Error(
      "useWorkspaceRuntime must be used within MyAssistantProvider.",
    );
  }
  return context;
}

export function useOptionalWorkspaceExecutionRuntime():
  WorkspaceExecutionRuntimeContextValue | undefined {
  return useContext(WorkspaceExecutionRuntimeContext);
}

export function useWorkspaceExecutionRuntime(): WorkspaceExecutionRuntimeContextValue {
  const context = useContext(WorkspaceExecutionRuntimeContext);
  if (!context) {
    throw new Error(
      "useWorkspaceExecutionRuntime must be used within MyAssistantProvider.",
    );
  }
  return context;
}
