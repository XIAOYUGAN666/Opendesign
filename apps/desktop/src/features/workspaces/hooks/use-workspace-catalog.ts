"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  WorkspacesClientError,
  type WorkspacesClient,
} from "@/features/workspaces/workspaces-client";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";

export type WorkspaceCatalogPhase = "loading" | "ready" | "unavailable";

export type WorkspaceCatalogState = {
  readonly phase: WorkspaceCatalogPhase;
  readonly activeWorkspaces: readonly WorkspaceSummary[];
  readonly listedWorkspaces: readonly WorkspaceSummary[];
  readonly archivedWorkspaces: readonly WorkspaceSummary[];
  readonly byId: ReadonlyMap<string, WorkspaceSummary>;
  readonly error: WorkspacesClientError | null;
};

export type UseWorkspaceCatalogOptions = {
  readonly client?: Pick<WorkspacesClient, "listWorkspaces"> | null;
  readonly enabled?: boolean;
};

export type UseWorkspaceCatalogResult = WorkspaceCatalogState & {
  readonly reload: (throwOnError?: boolean) => Promise<void>;
};

function emptyState(phase: WorkspaceCatalogPhase): WorkspaceCatalogState {
  return {
    phase,
    activeWorkspaces: [],
    listedWorkspaces: [],
    archivedWorkspaces: [],
    byId: new Map(),
    error: null,
  };
}

function safeWorkspaceError(value: unknown): WorkspacesClientError {
  if (value instanceof WorkspacesClientError) return value;
  return new WorkspacesClientError("apiUnavailable");
}

export function useWorkspaceCatalog({
  client = null,
  enabled = true,
}: UseWorkspaceCatalogOptions = {}): UseWorkspaceCatalogResult {
  const [state, setState] = useState<WorkspaceCatalogState>(() =>
    emptyState(enabled && client ? "loading" : "unavailable"),
  );
  const generationRef = useRef(0);

  const reload = useCallback(
    async (throwOnError = false) => {
      const generation = ++generationRef.current;
      if (!enabled || !client) {
        setState(emptyState("unavailable"));
        if (throwOnError) throw new WorkspacesClientError("apiUnavailable");
        return;
      }
      setState((current) => ({ ...current, phase: "loading", error: null }));
      try {
        const workspaces = await client.listWorkspaces({
          includeArchived: true,
          includeUnlisted: true,
        });
        if (generationRef.current !== generation) return;
        const activeWorkspaces = workspaces.filter(
          (workspace) => workspace.status !== "archived",
        );
        const archivedWorkspaces = workspaces.filter(
          (workspace) => workspace.status === "archived",
        );
        setState({
          phase: "ready",
          activeWorkspaces,
          listedWorkspaces: activeWorkspaces.filter(
            (workspace) => workspace.isListed,
          ),
          archivedWorkspaces,
          byId: new Map(
            workspaces.map((workspace) => [workspace.id, workspace]),
          ),
          error: null,
        });
      } catch (error) {
        if (generationRef.current !== generation) return;
        setState((current) => ({
          ...current,
          phase: "unavailable",
          error: safeWorkspaceError(error),
        }));
        if (throwOnError) throw safeWorkspaceError(error);
      }
    },
    [client, enabled],
  );

  useEffect(() => {
    // This effect starts the asynchronous API synchronization owned by reload.
    // The first state transition is intentional: it exposes the loading phase.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
    return () => {
      generationRef.current += 1;
    };
  }, [reload]);

  return useMemo(() => ({ ...state, reload }), [reload, state]);
}
