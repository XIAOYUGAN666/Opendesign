import type { ThreadAssistantMessagePart } from "@assistant-ui/react";

export type TurnActivityStateV1 = Readonly<{
  schemaVersion: 1;
  activityId: string;
  initialRunId: string;
  userMessageId: string;
  assistantMessageId: string | null;
  boundaryParentMessageId: string | null;
  status: "running" | "completed";
  startedAt: string;
  hasToolActivity: boolean;
  completedAt?: string;
  elapsedMs?: number;
  elapsedKind: "graph_wall_clock";
  includesApprovalWait: true;
}>;

export type TurnActivityParseResult =
  | Readonly<{ status: "valid"; value: TurnActivityStateV1 }>
  | Readonly<{ status: "invalid" }>;

const MAX_SAFE_INTEGER = Number.MAX_SAFE_INTEGER;
const BASE_KEYS = [
  "schemaVersion",
  "activityId",
  "initialRunId",
  "userMessageId",
  "assistantMessageId",
  "boundaryParentMessageId",
  "status",
  "startedAt",
  "hasToolActivity",
  "elapsedKind",
  "includesApprovalWait",
] as const;

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function identifier(value: unknown): value is string {
  return (
    typeof value === "string" &&
    [...value].length >= 1 &&
    [...value].length <= 512 &&
    [...value].every((character) => {
      const code = character.codePointAt(0)!;
      return code >= 32 && code !== 127;
    })
  );
}

function timestamp(value: unknown): value is string {
  if (
    typeof value !== "string" ||
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(value)
  )
    return false;
  const milliseconds = Date.parse(value);
  if (!Number.isFinite(milliseconds)) return false;
  const normalized = value.includes(".") ? value : value.replace("Z", ".000Z");
  return new Date(milliseconds).toISOString() === normalized;
}

function safeInteger(value: unknown): value is number {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= MAX_SAFE_INTEGER
  );
}

export function parseTurnActivity(value: unknown): TurnActivityParseResult {
  if (!record(value)) return { status: "invalid" };
  const completionKeys =
    value.status === "completed" ? ["completedAt", "elapsedMs"] : [];
  const expected = new Set<string>([...BASE_KEYS, ...completionKeys]);
  if (
    Object.keys(value).length !== expected.size ||
    Object.keys(value).some((key) => !expected.has(key)) ||
    [...expected].some((key) => !Object.hasOwn(value, key)) ||
    value.schemaVersion !== 1 ||
    !identifier(value.activityId) ||
    !identifier(value.initialRunId) ||
    !identifier(value.userMessageId) ||
    (value.assistantMessageId !== null &&
      !identifier(value.assistantMessageId)) ||
    (value.boundaryParentMessageId !== null &&
      !identifier(value.boundaryParentMessageId)) ||
    (value.status !== "running" && value.status !== "completed") ||
    !timestamp(value.startedAt) ||
    typeof value.hasToolActivity !== "boolean" ||
    value.elapsedKind !== "graph_wall_clock" ||
    value.includesApprovalWait !== true ||
    (value.status === "completed" &&
      (!timestamp(value.completedAt) || !safeInteger(value.elapsedMs)))
  ) {
    return { status: "invalid" };
  }
  return { status: "valid", value: value as TurnActivityStateV1 };
}

export function parseTurnActivityBoundary(
  part: ThreadAssistantMessagePart,
): TurnActivityParseResult {
  if (
    part.type !== "data" ||
    part.name !== "turn_activity_boundary" ||
    !("data" in part)
  )
    return { status: "invalid" };
  const parsed = parseTurnActivity(part.data);
  if (
    parsed.status !== "valid" ||
    parsed.value.status !== "completed" ||
    !parsed.value.hasToolActivity ||
    parsed.value.assistantMessageId === null ||
    parsed.value.boundaryParentMessageId === null
  )
    return { status: "invalid" };
  return parsed;
}

export function formatTurnDuration(
  elapsedMs: number,
): Readonly<{ compact: string; accessible: string }> | undefined {
  if (!safeInteger(elapsedMs)) return undefined;
  const seconds = Math.floor(elapsedMs / 1000);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remaining = seconds % 60;
  if (hours > 0) {
    return {
      compact: `${hours}h ${String(minutes).padStart(2, "0")}m ${String(remaining).padStart(2, "0")}s`,
      accessible: `${hours} 小时 ${minutes} 分 ${remaining} 秒`,
    };
  }
  if (minutes > 0)
    return {
      compact: `${minutes}m ${String(remaining).padStart(2, "0")}s`,
      accessible: `${minutes} 分 ${remaining} 秒`,
    };
  return { compact: `${remaining}s`, accessible: `${remaining} 秒` };
}
