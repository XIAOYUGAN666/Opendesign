import type { AgentServerConnection } from "./agent-server-contract";

export type ProjectExecutionReason =
  | "PROJECT_UNAVAILABLE"
  | "WORKSPACE_BINDING_CHANGED"
  | "PROJECT_WORKSPACE_BUSY"
  | "WORKSPACE_SYNC_CONFLICT"
  | "WORKSPACE_APPLY_RECOVERY_REQUIRED";

export type ProjectExecutionReadiness = {
  readonly schemaVersion: 1;
  readonly projectId: string;
  readonly workspaceBindingVersion: number;
  readonly ready: boolean;
  readonly reason: ProjectExecutionReason | null;
  readonly occupiedThreadId: string | null;
  readonly changeSetId: string | null;
  readonly expiresAt: string | null;
};

export type ProjectRuntimeClientError = {
  readonly category: "unavailable" | "contractViolation" | "forbidden";
};

const UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/u;

const REASONS: readonly ProjectExecutionReason[] = [
  "PROJECT_UNAVAILABLE",
  "WORKSPACE_BINDING_CHANGED",
  "PROJECT_WORKSPACE_BUSY",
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

export function isProjectExecutionReason(
  value: unknown,
): value is ProjectExecutionReason {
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

export function parseProjectExecutionReadiness(
  value: unknown,
): ProjectExecutionReadiness {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "schemaVersion",
      "projectId",
      "workspaceBindingVersion",
      "ready",
      "reason",
      "occupiedThreadId",
      "changeSetId",
      "expiresAt",
    ]) ||
    value.schemaVersion !== 1 ||
    !isUuid(value.projectId) ||
    typeof value.workspaceBindingVersion !== "number" ||
    !Number.isSafeInteger(value.workspaceBindingVersion) ||
    value.workspaceBindingVersion <= 0 ||
    typeof value.ready !== "boolean" ||
    (value.reason !== null && !isProjectExecutionReason(value.reason)) ||
    (value.occupiedThreadId !== null && !isUuid(value.occupiedThreadId)) ||
    (value.changeSetId !== null && !isUuid(value.changeSetId)) ||
    (value.expiresAt !== null && !isUtcTimestamp(value.expiresAt))
  ) {
    throw new Error("Invalid Project execution readiness");
  }

  if (
    (value.ready &&
      (value.reason !== null ||
        value.occupiedThreadId !== null ||
        value.changeSetId !== null ||
        value.expiresAt !== null)) ||
    (!value.ready && value.reason === null)
  ) {
    throw new Error("Invalid Project execution readiness");
  }

  return value as ProjectExecutionReadiness;
}

export function projectRuntimeReadinessUrl(
  connection: AgentServerConnection,
  projectId: string,
  workspaceBindingVersion: number,
  threadId?: string,
): string {
  if (!isUuid(projectId) || !Number.isSafeInteger(workspaceBindingVersion)) {
    throw new Error("Invalid Project execution readiness request");
  }
  if (workspaceBindingVersion <= 0) {
    throw new Error("Invalid Project execution readiness request");
  }
  if (threadId !== undefined && !isUuid(threadId)) {
    throw new Error("Invalid Project execution readiness request");
  }
  const query = new URLSearchParams({
    bindingVersion: String(workspaceBindingVersion),
  });
  if (threadId !== undefined) query.set("threadId", threadId);
  return `${connection.agentServerUrl}/project-runtime/projects/${projectId}/readiness?${query.toString()}`;
}
