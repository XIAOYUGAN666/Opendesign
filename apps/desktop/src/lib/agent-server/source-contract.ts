import type { SourcePresentation } from "./generated/presentation-contract";
export type {
  SourcePresentation,
  ValidatedSource,
} from "./generated/presentation-contract";

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const snapshot = /^[0-9a-f]{64}$/;
const branches = new Set(["text_dense", "text_sparse", "multimodal_dense"]);
function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function text(value: unknown, max: number, empty = false): value is string {
  return (
    typeof value === "string" &&
    (empty || value.length > 0) &&
    value.length <= max
  );
}
function keys(
  value: Record<string, unknown>,
  allowed: readonly string[],
): boolean {
  return Object.keys(value).every((key) => allowed.includes(key));
}
const safeKeys = [
  "knowledgeBaseId",
  "knowledgeBaseName",
  "documentId",
  "documentName",
  "versionId",
  "pointId",
  "pointKind",
  "pageIndex",
  "pageRange",
  "excerpt",
  "mimeType",
  "hasVisual",
  "retrievalBranches",
];
function safeSource(item: Record<string, unknown>): boolean {
  const range = item.pageRange;
  return (
    [item.knowledgeBaseId, item.documentId, item.versionId, item.pointId].every(
      (id) => typeof id === "string" && uuid.test(id),
    ) &&
    text(item.knowledgeBaseName, 120) &&
    text(item.documentName, 255) &&
    text(item.pointKind, 40) &&
    text(item.excerpt, 2000, true) &&
    (item.pageIndex == null ||
      (Number.isSafeInteger(item.pageIndex) &&
        (item.pageIndex as number) >= 0)) &&
    (range == null ||
      (Array.isArray(range) &&
        range.length === 2 &&
        range.every((n) => Number.isSafeInteger(n)) &&
        range[0] >= 0 &&
        range[1] >= range[0] &&
        (item.pageIndex == null ||
          ((item.pageIndex as number) >= range[0] &&
            (item.pageIndex as number) <= range[1])))) &&
    (item.mimeType == null ||
      ["image/png", "image/jpeg", "image/webp"].includes(
        String(item.mimeType),
      )) &&
    (item.hasVisual === undefined || typeof item.hasVisual === "boolean") &&
    (item.retrievalBranches === undefined ||
      (Array.isArray(item.retrievalBranches) &&
        item.retrievalBranches.every(
          (branch) => typeof branch === "string" && branches.has(branch),
        )))
  );
}
export function parseSourcePresentation(
  value: unknown,
): SourcePresentation | undefined {
  if (
    !record(value) ||
    !keys(value, ["schemaVersion", "sourceMessageId", "sources"]) ||
    value.schemaVersion !== 1 ||
    !text(value.sourceMessageId, 512) ||
    !Array.isArray(value.sources)
  )
    return undefined;
  if (
    !value.sources.every(
      (item) =>
        record(item) &&
        keys(item, [
          ...safeKeys,
          "evidenceKey",
          "sourceId",
          "snapshotId",
          "searchToolCallId",
          "taskToolCallId",
        ]) &&
        safeSource(item) &&
        text(item.evidenceKey, 128) &&
        /^[A-Za-z0-9_-]+$/.test(item.evidenceKey) &&
        typeof item.snapshotId === "string" &&
        snapshot.test(item.snapshotId) &&
        item.sourceId === `${item.snapshotId}:${item.evidenceKey}` &&
        text(item.searchToolCallId, 512) &&
        text(item.taskToolCallId, 512),
    )
  )
    return undefined;
  return value as unknown as SourcePresentation;
}

export type LegacySourceDisplay = Readonly<{
  sourceMessageId: string;
  taskToolCallId: string;
  snapshotId: string;
  citations: readonly Readonly<{
    evidenceId: string;
    knowledgeBaseName: string;
    documentName: string;
    pageIndex?: number | null;
    pageRange?: readonly number[] | null;
    excerpt: string;
  }>[];
}>;

/** Old sources are safe read-only display, never current result or task state. */
export function readLegacySourceDisplay(
  value: unknown,
  context: { historyReadOnly: boolean; sourceMessageId: string },
): LegacySourceDisplay | undefined {
  if (
    !context.historyReadOnly ||
    !text(context.sourceMessageId, 512) ||
    !record(value) ||
    !keys(value, [
      "schemaVersion",
      "taskToolCallId",
      "snapshotId",
      "citations",
    ]) ||
    value.schemaVersion !== 1 ||
    !text(value.taskToolCallId, 512) ||
    typeof value.snapshotId !== "string" ||
    !snapshot.test(value.snapshotId) ||
    !Array.isArray(value.citations) ||
    value.citations.length > 20
  )
    return undefined;
  if (
    !value.citations.every(
      (item) =>
        record(item) &&
        keys(item, [
          ...safeKeys.filter((key) => key !== "mimeType"),
          "evidenceId",
        ]) &&
        typeof item.evidenceId === "string" &&
        /^E[1-9][0-9]*$/.test(item.evidenceId) &&
        safeSource(item),
    )
  )
    return undefined;
  if (
    new Set(value.citations.map((item) => item.evidenceId)).size !==
    value.citations.length
  )
    return undefined;
  return {
    sourceMessageId: context.sourceMessageId,
    taskToolCallId: value.taskToolCallId,
    snapshotId: value.snapshotId,
    citations: value.citations.map((item) => ({
      evidenceId: item.evidenceId,
      knowledgeBaseName: item.knowledgeBaseName,
      documentName: item.documentName,
      pageIndex: item.pageIndex,
      pageRange: item.pageRange,
      excerpt: item.excerpt,
    })),
  };
}
