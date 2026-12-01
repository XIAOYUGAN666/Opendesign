"use client";

import { useEffect, useMemo, useReducer, useRef, useState } from "react";

import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import {
  createWorkspaceRuntimeClient,
  type WorkspaceRuntimeClient,
} from "@/features/workspaces/workspace-runtime-client";
import type {
  WorkspaceExecutionReadiness,
  WorkspaceRuntimeClientError,
} from "@/features/workspaces/workspace-runtime-contract";

const NORMAL_REFRESH_MS = 30_000;
const ACTIVE_REFRESH_MS = 5_000;

export type WorkspaceExecutionReadinessState =
  | { readonly phase: "idle"; readonly readiness: null }
  | {
      readonly phase: "loading";
      readonly readiness: WorkspaceExecutionReadiness | null;
    }
  | { readonly phase: "ready"; readonly readiness: WorkspaceExecutionReadiness }
  | {
      readonly phase: "failed";
      readonly readiness: WorkspaceExecutionReadiness | null;
      readonly error: WorkspaceRuntimeClientError;
    };

export type UseWorkspaceExecutionReadinessOptions = {
  readonly connection: AgentServerConnection | null;
  readonly workspaceId: string | null;
  readonly workspaceBindingVersion: number | null;
  readonly threadId?: string | null;
  readonly client?: WorkspaceRuntimeClient;
};

const IDLE: WorkspaceExecutionReadinessState = {
  phase: "idle",
  readiness: null,
};

type StoredReadinessState = {
  readonly requestKey: string;
  readonly value: WorkspaceExecutionReadinessState;
};

function safeError(value: unknown): WorkspaceRuntimeClientError {
  if (
    value &&
    typeof value === "object" &&
    "category" in value &&
    ((value as { category?: unknown }).category === "unavailable" ||
      (value as { category?: unknown }).category === "forbidden" ||
      (value as { category?: unknown }).category === "contractViolation")
  ) {
    return value as WorkspaceRuntimeClientError;
  }
  return { category: "unavailable" };
}

function refreshInterval(state: WorkspaceExecutionReadinessState): number {
  const reason = state.readiness?.reason;
  return reason === "WORKSPACE_BUSY" ||
    reason === "WORKSPACE_SYNC_CONFLICT" ||
    reason === "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    ? ACTIVE_REFRESH_MS
    : NORMAL_REFRESH_MS;
}

export function useWorkspaceExecutionReadiness({
  connection,
  workspaceId,
  workspaceBindingVersion,
  threadId = null,
  client: providedClient,
}: UseWorkspaceExecutionReadinessOptions) {
  const client = useMemo(
    () =>
      providedClient ??
      (connection ? createWorkspaceRuntimeClient({ connection }) : null),
    [connection, providedClient],
  );
  const [stored, setStored] = useState<StoredReadinessState | null>(null);
  const [refreshGeneration, refresh] = useReducer((value) => value + 1, 0);
  const requestId = useRef(0);
  const requestKey =
    client && workspaceId && workspaceBindingVersion
      ? `${connection?.agentServerUrl ?? ""}\u0000${connection?.uiAccessToken ?? ""}\u0000${workspaceId}\u0000${workspaceBindingVersion}\u0000${threadId ?? ""}`
      : null;
  const state = useMemo<WorkspaceExecutionReadinessState>(
    () =>
      requestKey === null
        ? IDLE
        : stored?.requestKey === requestKey
          ? stored.value
          : { phase: "loading", readiness: null },
    [requestKey, stored],
  );

  useEffect(() => {
    if (!client || !workspaceId || !workspaceBindingVersion || !requestKey) {
      requestId.current += 1;
      return;
    }
    const operation = ++requestId.current;
    const controller = new AbortController();
    void client
      .getReadiness(
        workspaceId,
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
    workspaceId,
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
