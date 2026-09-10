import {
  parseAgentServerConnection,
  type AgentServerConnection,
} from "./agent-server-contract";

export type ThreadProjectMigrationStatus = {
  readonly schemaVersion: 1;
  readonly status: "idle" | "running" | "failed" | "complete";
  readonly legacyProjectId: string | null;
  readonly cursor: number;
  readonly scannedCount: number;
  readonly migratedCount: number;
  readonly skippedCount: number;
  readonly remainingCount: number;
  readonly lastErrorCode: string | null;
  readonly startedAt: string | null;
  readonly updatedAt: string;
  readonly completedAt: string | null;
};

export type MigrationStatusErrorCategory =
  "agentUnavailable" | "unauthorized" | "contractViolation";

export class MigrationStatusError extends Error {
  readonly category: MigrationStatusErrorCategory;

  constructor(category: MigrationStatusErrorCategory) {
    super("Thread Project migration status is unavailable");
    this.name = "MigrationStatusError";
    this.category = category;
  }
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const MIGRATION_STATUS_PATH = "/application/migrations/thread-project-bindings";
const MAX_RESPONSE_BYTES = 64 * 1024;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(
  value: Record<string, unknown>,
  expectedKeys: readonly string[],
): boolean {
  const keys = Object.keys(value);
  return (
    keys.length === expectedKeys.length &&
    expectedKeys.every((key) => Object.hasOwn(value, key))
  );
}

function isTimestamp(value: unknown): value is string {
  return typeof value === "string" && !Number.isNaN(Date.parse(value));
}

function isNullableTimestamp(value: unknown): value is string | null {
  return value === null || isTimestamp(value);
}

function isCounter(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

export function parseThreadProjectMigrationStatus(
  value: unknown,
): ThreadProjectMigrationStatus {
  const keys = [
    "schemaVersion",
    "status",
    "legacyProjectId",
    "cursor",
    "scannedCount",
    "migratedCount",
    "skippedCount",
    "remainingCount",
    "lastErrorCode",
    "startedAt",
    "updatedAt",
    "completedAt",
  ] as const;
  if (
    !isRecord(value) ||
    !hasExactKeys(value, keys) ||
    value.schemaVersion !== 1 ||
    (value.status !== "idle" &&
      value.status !== "running" &&
      value.status !== "failed" &&
      value.status !== "complete") ||
    !(
      value.legacyProjectId === null ||
      (typeof value.legacyProjectId === "string" &&
        UUID_PATTERN.test(value.legacyProjectId))
    ) ||
    !keys.slice(3, 8).every((key) => isCounter(value[key])) ||
    !(
      value.lastErrorCode === null ||
      (typeof value.lastErrorCode === "string" &&
        /^[A-Z0-9_]{1,64}$/u.test(value.lastErrorCode))
    ) ||
    !isNullableTimestamp(value.startedAt) ||
    !isTimestamp(value.updatedAt) ||
    !isNullableTimestamp(value.completedAt)
  ) {
    throw new MigrationStatusError("contractViolation");
  }

  return {
    schemaVersion: 1,
    status: value.status,
    legacyProjectId: value.legacyProjectId,
    cursor: value.cursor as number,
    scannedCount: value.scannedCount as number,
    migratedCount: value.migratedCount as number,
    skippedCount: value.skippedCount as number,
    remainingCount: value.remainingCount as number,
    lastErrorCode: value.lastErrorCode,
    startedAt: value.startedAt,
    updatedAt: value.updatedAt,
    completedAt: value.completedAt,
  };
}

export type MigrationStatusClientOptions = {
  readonly agentServerUrl: string;
  readonly uiAccessToken: string;
  readonly fetchImpl?: typeof fetch;
  readonly timeoutMs?: number;
};

export async function getThreadProjectMigrationStatus({
  agentServerUrl,
  uiAccessToken,
  fetchImpl = globalThis.fetch.bind(globalThis),
  timeoutMs = 3_000,
}: MigrationStatusClientOptions): Promise<ThreadProjectMigrationStatus> {
  let connection: AgentServerConnection;
  try {
    connection = parseAgentServerConnection({
      agentServerUrl,
      assistantId: "agent",
      uiAccessToken,
    });
  } catch {
    throw new MigrationStatusError("contractViolation");
  }

  const controller = new AbortController();
  const timeout = globalThis.setTimeout(() => controller.abort(), timeoutMs);
  try {
    let response: Response;
    try {
      response = await fetchImpl(
        `${connection.agentServerUrl}${MIGRATION_STATUS_PATH}`,
        {
          method: "GET",
          headers: { Authorization: `Bearer ${connection.uiAccessToken}` },
          signal: controller.signal,
          cache: "no-store",
        },
      );
    } catch {
      throw new MigrationStatusError("agentUnavailable");
    }
    if (response.status === 401 || response.status === 403) {
      throw new MigrationStatusError("unauthorized");
    }
    if (!response.ok) throw new MigrationStatusError("agentUnavailable");
    const contentLength = response.headers.get("content-length");
    if (contentLength !== null && Number(contentLength) > MAX_RESPONSE_BYTES) {
      throw new MigrationStatusError("contractViolation");
    }
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new MigrationStatusError("contractViolation");
    }
    return parseThreadProjectMigrationStatus(payload);
  } finally {
    globalThis.clearTimeout(timeout);
  }
}
