"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  ProjectsClientError,
  type ProjectsClient,
} from "@/lib/api-server/projects-client";
import type { ProjectSummary } from "@/lib/api-server/project-contract";

export type ProjectCatalogPhase = "loading" | "ready" | "unavailable";

export type ProjectCatalogState = {
  readonly phase: ProjectCatalogPhase;
  readonly activeProjects: readonly ProjectSummary[];
  readonly archivedProjects: readonly ProjectSummary[];
  readonly byId: ReadonlyMap<string, ProjectSummary>;
  readonly error: ProjectsClientError | null;
};

export type UseProjectCatalogOptions = {
  readonly client?: Pick<ProjectsClient, "listProjects"> | null;
  readonly enabled?: boolean;
};

export type UseProjectCatalogResult = ProjectCatalogState & {
  readonly reload: () => Promise<void>;
};

function emptyState(phase: ProjectCatalogPhase): ProjectCatalogState {
  return {
    phase,
    activeProjects: [],
    archivedProjects: [],
    byId: new Map(),
    error: null,
  };
}

function safeProjectError(value: unknown): ProjectsClientError {
  if (value instanceof ProjectsClientError) return value;
  return new ProjectsClientError("apiUnavailable");
}

export function useProjectCatalog({
  client = null,
  enabled = true,
}: UseProjectCatalogOptions = {}): UseProjectCatalogResult {
  const [state, setState] = useState<ProjectCatalogState>(() =>
    emptyState(enabled && client ? "loading" : "unavailable"),
  );
  const generationRef = useRef(0);

  const reload = useCallback(async () => {
    const generation = ++generationRef.current;
    if (!enabled || !client) {
      setState(emptyState("unavailable"));
      return;
    }
    setState((current) => ({ ...current, phase: "loading", error: null }));
    try {
      const projects = await client.listProjects({ includeArchived: true });
      if (generationRef.current !== generation) return;
      const activeProjects = projects.filter(
        (project) => project.status !== "archived",
      );
      const archivedProjects = projects.filter(
        (project) => project.status === "archived",
      );
      setState({
        phase: "ready",
        activeProjects,
        archivedProjects,
        byId: new Map(projects.map((project) => [project.id, project])),
        error: null,
      });
    } catch (error) {
      if (generationRef.current !== generation) return;
      setState({
        ...emptyState("unavailable"),
        error: safeProjectError(error),
      });
    }
  }, [client, enabled]);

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
