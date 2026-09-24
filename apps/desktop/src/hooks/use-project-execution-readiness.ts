"use client";

import { useEffect, useMemo, useReducer, useRef, useState } from "react";

import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import {
  createProjectRuntimeClient,
  type ProjectRuntimeClient,
} from "@/lib/agent-server/project-runtime-client";
import type {
  ProjectExecutionReadiness,
  ProjectRuntimeClientError,
} from "@/lib/agent-server/project-runtime-contract";

const NORMAL_REFRESH_MS = 30_000;
const ACTIVE_REFRESH_MS = 5_000;

export type ProjectExecutionReadinessState =
  | { readonly phase: "idle"; readonly readiness: null }
  | {
      readonly phase: "loading";
      readonly readiness: ProjectExecutionReadiness | null;
    }
  | { readonly phase: "ready"; readonly readiness: ProjectExecutionReadiness }
  | {
      readonly phase: "failed";
      readonly readiness: ProjectExecutionReadiness | null;
      readonly error: ProjectRuntimeClientError;
    };

export type UseProjectExecutionReadinessOptions = {
  readonly connection: AgentServerConnection | null;
  readonly projectId: string | null;
  readonly workspaceBindingVersion: number | null;
  readonly threadId?: string | null;
  readonly client?: ProjectRuntimeClient;
};

const IDLE: ProjectExecutionReadinessState = { phase: "idle", readiness: null };

type StoredReadinessState = {
  readonly requestKey: string;
  readonly value: ProjectExecutionReadinessState;
};

function safeError(value: unknown): ProjectRuntimeClientError {
  if (
    value &&
    typeof value === "object" &&
    "category" in value &&
    ((value as { category?: unknown }).category === "unavailable" ||
      (value as { category?: unknown }).category === "forbidden" ||
      (value as { category?: unknown }).category === "contractViolation")
  ) {
    return value as ProjectRuntimeClientError;
  }
  return { category: "unavailable" };
}

function refreshInterval(state: ProjectExecutionReadinessState): number {
  const reason = state.readiness?.reason;
  return reason === "PROJECT_WORKSPACE_BUSY" ||
    reason === "WORKSPACE_SYNC_CONFLICT" ||
    reason === "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    ? ACTIVE_REFRESH_MS
    : NORMAL_REFRESH_MS;
}

export function useProjectExecutionReadiness({
  connection,
  projectId,
  workspaceBindingVersion,
  threadId = null,
  client: providedClient,
}: UseProjectExecutionReadinessOptions) {
  const client = useMemo(
    () =>
      providedClient ??
      (connection ? createProjectRuntimeClient({ connection }) : null),
    [connection, providedClient],
  );
  const [stored, setStored] = useState<StoredReadinessState | null>(null);
  const [refreshGeneration, refresh] = useReducer((value) => value + 1, 0);
  const requestId = useRef(0);
  const requestKey =
    client && projectId && workspaceBindingVersion
      ? `${connection?.agentServerUrl ?? ""}\u0000${connection?.uiAccessToken ?? ""}\u0000${projectId}\u0000${workspaceBindingVersion}\u0000${threadId ?? ""}`
      : null;
  const state = useMemo<ProjectExecutionReadinessState>(
    () =>
      requestKey === null
        ? IDLE
        : stored?.requestKey === requestKey
          ? stored.value
          : { phase: "loading", readiness: null },
    [requestKey, stored],
  );

  useEffect(() => {
    if (!client || !projectId || !workspaceBindingVersion || !requestKey) {
      requestId.current += 1;
      return;
    }
    const operation = ++requestId.current;
    const controller = new AbortController();
    void client
      .getReadiness(
        projectId,
        workspaceBindingVersion,
        threadId ?? undefined,
        controller.signal,
      )
      .then((readiness) => {
        if (requestId.current === operation) {
          setStored({
            requestKey,
            value: { phase: "ready", readiness },
          });
        }
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted || requestId.current !== operation)
          return;
        setStored((current) => ({
          requestKey,
          value: {
            phase: "failed",
            readiness:
              current?.requestKey === requestKey
                ? current.value.readiness
                : null,
            error: safeError(caught),
          },
        }));
      });
    return () => controller.abort();
  }, [
    client,
    projectId,
    refreshGeneration,
    requestKey,
    threadId,
    workspaceBindingVersion,
  ]);

  useEffect(() => {
    if (!requestKey) return;
    const interval = globalThis.setInterval(refresh, refreshInterval(state));
    return () => globalThis.clearInterval(interval);
  }, [refresh, requestKey, state]);

  useEffect(() => {
    if (!requestKey) return;
    const onFocus = () => refresh();
    globalThis.addEventListener("focus", onFocus);
    return () => globalThis.removeEventListener("focus", onFocus);
  }, [refresh, requestKey]);

  return { state, refresh } as const;
}
