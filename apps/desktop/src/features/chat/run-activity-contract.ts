import type {
  RunActivityRecord,
  SourceActivityRecord,
  MCPToolDisplay,
} from "./generated/presentation-contract";
import Ajv2020 from "ajv/dist/2020";
import presentationSchema from "./generated/presentation-contract.schema.json";
import {
  getExternalStoreMessages,
  type ThreadMessage,
} from "@assistant-ui/react";
export type { RunActivityRecord } from "./generated/presentation-contract";
const validToolDisplay = new Ajv2020({
  strict: false,
  validateFormats: false,
}).compile<MCPToolDisplay>({
  $defs: presentationSchema.$defs,
  $ref: "#/$defs/MCPToolDisplay",
});

/** Read original AI identities without mutating the official immutable snapshot. */
export function getSourceMessageIds(
  input: ThreadMessage | ThreadMessage["content"][number],
): string[] {
  return getExternalStoreMessages<unknown>({ ...input }).flatMap((raw) => {
    if (!raw || typeof raw !== "object") return [];
    const item = raw as { id?: unknown; role?: unknown; type?: unknown };
    return typeof item.id === "string" &&
      (item.role === "assistant" || item.type === "ai")
      ? [item.id]
      : [];
  });
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const dated =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;
const base = [
  "taskToolCallId",
  "schemaVersion",
  "recordKind",
  "threadId",
  "logicalRunId",
  "transportRunId",
  "branchCheckpointId",
];
function timestamp(value: unknown): value is string {
  return (
    typeof value === "string" &&
    dated.test(value) &&
    Number.isFinite(Date.parse(value))
  );
}
export function parseRunActivityRecord(
  value: unknown,
): RunActivityRecord | undefined {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    return undefined;
  const item = value as Record<string, unknown>;
  if (
    item.schemaVersion !== 1 ||
    ![item.threadId, item.logicalRunId, item.transportRunId].every(
      (id) => typeof id === "string" && uuid.test(id),
    )
  )
    return undefined;
  if (
    item.branchCheckpointId != null &&
    (typeof item.branchCheckpointId !== "string" ||
      !item.branchCheckpointId ||
      item.branchCheckpointId.length > 128)
  )
    return undefined;
  if (
    item.taskToolCallId != null &&
    (typeof item.taskToolCallId !== "string" ||
      !item.taskToolCallId ||
      item.taskToolCallId.length > 512)
  )
    return undefined;
  const allowed = [
    ...base,
    ...(item.recordKind === "run"
      ? [
          "startedAt",
          "terminal",
          "terminalAt",
          "userMessageId",
          "canSteer",
          "canPause",
        ]
      : ["sourceMessageId", "classification", "toolDisplays"]),
  ];
  if (Object.keys(item).some((key) => !allowed.includes(key))) return undefined;
  if (item.recordKind === "run") {
    if (!timestamp(item.startedAt)) return undefined;
    if (item.canSteer != null && typeof item.canSteer !== "boolean")
      return undefined;
    if (item.canPause != null && typeof item.canPause !== "boolean")
      return undefined;
    if (
      item.userMessageId != null &&
      (typeof item.userMessageId !== "string" ||
        !item.userMessageId ||
        item.userMessageId.length > 512)
    )
      return undefined;
    if (item.terminal != null) {
      if (
        !["complete", "error", "cancelled"].includes(String(item.terminal)) ||
        !timestamp(item.terminalAt) ||
        Date.parse(item.terminalAt) < Date.parse(item.startedAt)
      )
        return undefined;
    } else if (item.terminalAt != null) return undefined;
  } else if (item.recordKind === "source") {
    if (
      typeof item.sourceMessageId !== "string" ||
      !item.sourceMessageId ||
      item.sourceMessageId.length > 512 ||
      !["commentary", "answer", "attention"].includes(
        String(item.classification),
      )
    )
      return undefined;
  } else return undefined;
  if (item.recordKind === "source" && "toolDisplays" in item) {
    const values = Array.isArray(item.toolDisplays) ? item.toolDisplays : [];
    const valid = values.filter((value): value is MCPToolDisplay =>
      validToolDisplay(value),
    );
    return { ...item, toolDisplays: valid } as unknown as RunActivityRecord;
  }
  return item as unknown as RunActivityRecord;
}

export function readToolDisplay(
  source: SourceActivityRecord,
  toolCallId: string,
  toolName: string,
) {
  const matches =
    source.toolDisplays?.filter(
      (item) =>
        item.toolCallId === toolCallId && item.adapterToolName === toolName,
    ) ?? [];
  return matches.length === 1 ? matches[0] : undefined;
}
