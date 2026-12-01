import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";

export type WorkspaceExecutionReason =
  | "WORKSPACE_UNAVAILABLE"
  | "WORKSPACE_BINDING_CHANGED"
  | "WORKSPACE_BUSY"
  | "WORKSPACE_SYNC_CONFLICT"
  | "WORKSPACE_APPLY_RECOVERY_REQUIRED";

export type WorkspaceExecutionReadiness = {
  readonly schemaVersion: 1;
  readonly workspaceId: string;
  readonly workspaceBindingVersion: number;
  readonly ready: boolean;
  readonly reason: WorkspaceExecutionReason | null;
  readonly occupiedThreadId: string | null;
  readonly changeSetId: string | null;
  readonly expiresAt: string | null;
};

export type WorkspaceRuntimeClientError = {
  readonly category: "unavailable" | "contractViolation" | "forbidden";
};

const UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/u;

const REASONS: readonly WorkspaceExecutionReason[] = [
  "WORKSPACE_UNAVAILABLE",
  "WORKSPACE_BINDING_CHANGED",
  "WORKSPACE_BUSY",
  "WORKSPACE_SYNC_CONFLICT",
  "WORKSPACE_APPLY_RECOVERY_REQUIRED",
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(
  value: Record<string, unknown>,
  expected: readonly string[],
): boolean {
  const keys = Object.keys(value);
  return (
    keys.length === expected.length &&
    expected.every((key) => Object.hasOwn(value, key))
  );
}

export function isUuid(value: unknown): value is string {
  return typeof value === "string" && UUID.test(value);
}

export function isWorkspaceExecutionReason(
  value: unknown,
): value is WorkspaceExecutionReason {
  return (
    typeof value === "string" && REASONS.some((reason) => reason === value)
  );
}

function isUtcTimestamp(value: unknown): value is string {
  return (
    typeof value === "string" &&
    /^\d{4}-\d{2}-\d{2}T/u.test(value) &&
    Number.isFinite(Date.parse(value))
  );
}

export function parseWorkspaceExecutionReadiness(
  value: unknown,
): WorkspaceExecutionReadiness {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "schemaVersion",
      "workspaceId",
      "workspaceBindingVersion",
      "ready",
      "reason",
      "occupiedThreadId",
      "changeSetId",
      "expiresAt",
    ]) ||
    value.schemaVersion !== 1 ||
    !isUuid(value.workspaceId) ||
    typeof value.workspaceBindingVersion !== "number" ||
    !Number.isSafeInteger(value.workspaceBindingVersion) ||
    value.workspaceBindingVersion <= 0 ||
    typeof value.ready !== "boolean" ||
    (value.reason !== null && !isWorkspaceExecutionReason(value.reason)) ||
    (value.occupiedThreadId !== null && !isUuid(value.occupiedThreadId)) ||
    (value.changeSetId !== null && !isUuid(value.changeSetId)) ||
    (value.expiresAt !== null && !isUtcTimestamp(value.expiresAt))
  ) {
    throw new Error("Invalid Workspace execution readiness");
  }

  if (
    (value.ready &&
      (value.reason !== null ||
        value.occupiedThreadId !== null ||
        value.changeSetId !== null ||
        value.expiresAt !== null)) ||
    (!value.ready && value.reason === null)
  ) {
    throw new Error("Invalid Workspace execution readiness");
  }

  return value as WorkspaceExecutionReadiness;
}

export function workspaceRuntimeReadinessUrl(
  connection: AgentServerConnection,
  workspaceId: string,
  workspaceBindingVersion: number,
  threadId?: string,
): string {
  if (!isUuid(workspaceId) || !Number.isSafeInteger(workspaceBindingVersion)) {
    throw new Error("Invalid Workspace execution readiness request");
  }
  if (workspaceBindingVersion <= 0) {
    throw new Error("Invalid Workspace execution readiness request");
  }
  if (threadId !== undefined && !isUuid(threadId)) {
    throw new Error("Invalid Workspace execution readiness request");
  }
  const query = new URLSearchParams({
    bindingVersion: String(workspaceBindingVersion),
  });
  if (threadId !== undefined) query.set("threadId", threadId);
  return `${connection.agentServerUrl}/workspace-runtime/workspaces/${workspaceId}/readiness?${query.toString()}`;
}
