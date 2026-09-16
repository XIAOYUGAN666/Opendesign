export type KnowledgeTaskArgs = Readonly<{
  description: string;
  subagentType: "knowledge-researcher";
}>;

/** Deep Agents' pinned task schema uses snake_case; streamed args may be partial. */
export function parseKnowledgeTaskArgs(
  value: unknown,
): KnowledgeTaskArgs | null {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    return null;
  const record = value as Record<string, unknown>;
  if (
    Object.keys(record).length !== 2 ||
    typeof record.description !== "string" ||
    !record.description.trim() ||
    record.description.length > 2048 ||
    record.subagent_type !== "knowledge-researcher"
  )
    return null;
  return {
    description: record.description,
    subagentType: "knowledge-researcher",
  };
}

export type KnowledgeCitationV1 = Readonly<{
  evidenceId: string;
  knowledgeBaseId: string;
  knowledgeBaseName: string;
  documentId: string;
  documentName: string;
  versionId: string;
  pointId: string;
  pointKind: string;
  pageIndex: number | null;
  pageRange?: readonly [number, number] | null;
  excerpt: string;
  retrievalBranches: readonly (
    "text_dense" | "text_sparse" | "multimodal_dense"
  )[];
  hasVisual: boolean;
}>;

export type KnowledgeCitationsV1 = Readonly<{
  schemaVersion: 1;
  taskToolCallId: string;
  snapshotId: string;
  citations: readonly KnowledgeCitationV1[];
}>;

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const snapshot = /^[0-9a-f]{64}$/;
const evidenceId = /^E[1-9][0-9]*$/;
const branches = new Set(["text_dense", "text_sparse", "multimodal_dense"]);

function exactKeys(
  value: unknown,
  keys: readonly string[],
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.keys(value).length === keys.length &&
    keys.every((key) => Object.hasOwn(value, key))
  );
}

function citation(value: unknown): value is KnowledgeCitationV1 {
  const requiredKeys = [
    "evidenceId",
    "knowledgeBaseId",
    "knowledgeBaseName",
    "documentId",
    "documentName",
    "versionId",
    "pointId",
    "pointKind",
    "pageIndex",
    "excerpt",
    "retrievalBranches",
    "hasVisual",
  ];
  if (
    !exactKeys(value, requiredKeys) &&
    !exactKeys(value, [...requiredKeys, "pageRange"])
  )
    return false;
  const pageRange = value.pageRange;
  const validRange =
    pageRange === undefined ||
    pageRange === null ||
    (Array.isArray(pageRange) &&
      pageRange.length === 2 &&
      Number.isSafeInteger(pageRange[0]) &&
      Number.isSafeInteger(pageRange[1]) &&
      pageRange[0] >= 0 &&
      pageRange[1] >= pageRange[0] &&
      (value.pageIndex === null ||
        (typeof value.pageIndex === "number" &&
          pageRange[0] <= value.pageIndex &&
          value.pageIndex <= pageRange[1])));
  return (
    typeof value.evidenceId === "string" &&
    evidenceId.test(value.evidenceId) &&
    [
      value.knowledgeBaseId,
      value.documentId,
      value.versionId,
      value.pointId,
    ].every((id) => typeof id === "string" && uuid.test(id)) &&
    typeof value.knowledgeBaseName === "string" &&
    value.knowledgeBaseName.length > 0 &&
    value.knowledgeBaseName.length <= 120 &&
    typeof value.documentName === "string" &&
    value.documentName.length > 0 &&
    value.documentName.length <= 255 &&
    typeof value.pointKind === "string" &&
    value.pointKind.length > 0 &&
    value.pointKind.length <= 40 &&
    (value.pageIndex === null ||
      (Number.isSafeInteger(value.pageIndex) &&
        (value.pageIndex as number) >= 0)) &&
    validRange &&
    typeof value.excerpt === "string" &&
    value.excerpt.length <= 2000 &&
    Array.isArray(value.retrievalBranches) &&
    value.retrievalBranches.every(
      (branch: unknown) => typeof branch === "string" && branches.has(branch),
    ) &&
    typeof value.hasVisual === "boolean"
  );
}

export function parseKnowledgeCitations(
  value: unknown,
): KnowledgeCitationsV1 | null {
  if (
    !exactKeys(value, [
      "schemaVersion",
      "taskToolCallId",
      "snapshotId",
      "citations",
    ])
  )
    return null;
  if (
    value.schemaVersion !== 1 ||
    typeof value.taskToolCallId !== "string" ||
    !value.taskToolCallId ||
    value.taskToolCallId.length > 512 ||
    typeof value.snapshotId !== "string" ||
    !snapshot.test(value.snapshotId) ||
    !Array.isArray(value.citations) ||
    value.citations.length > 20 ||
    !value.citations.every(citation) ||
    new Set(value.citations.map((item: KnowledgeCitationV1) => item.evidenceId))
      .size !== value.citations.length
  )
    return null;
  return value as KnowledgeCitationsV1;
}

export type KnowledgeTaskOutcome = Readonly<{
  status: "success" | "partial" | "no_evidence" | "failed" | "stopped";
  snapshotId: string | null;
  citedEvidenceIds: readonly string[];
  evidenceCount: number;
}>;

/** The task JSON is used only for gating; its model-written answer is never rendered. */
export function parseKnowledgeTaskOutcome(
  value: unknown,
): KnowledgeTaskOutcome | null {
  if (
    typeof value !== "string" ||
    value.length > 100_000 ||
    value.includes("dataBase64")
  )
    return null;
  let raw: unknown;
  try {
    raw = JSON.parse(value);
  } catch {
    return null;
  }
  if (
    !exactKeys(raw, [
      "status",
      "answer",
      "cited_evidence_ids",
      "evidence",
      "limitations",
      "termination_reason",
      "snapshot_id",
      "attempts",
      "elapsed_ms",
    ])
  )
    return null;
  const status = raw.status;
  if (
    status !== "success" &&
    status !== "partial" &&
    status !== "no_evidence" &&
    status !== "failed" &&
    status !== "stopped"
  )
    return null;
  if (
    typeof raw.answer !== "string" ||
    raw.answer.length > 12_000 ||
    !Array.isArray(raw.cited_evidence_ids) ||
    raw.cited_evidence_ids.length > 20 ||
    !raw.cited_evidence_ids.every(
      (id: unknown) => typeof id === "string" && evidenceId.test(id),
    ) ||
    new Set(raw.cited_evidence_ids).size !== raw.cited_evidence_ids.length ||
    !Array.isArray(raw.evidence) ||
    raw.evidence.length > 20 ||
    !Array.isArray(raw.limitations) ||
    raw.limitations.length > 20 ||
    !raw.limitations.every(
      (item: unknown) => typeof item === "string" && item.length <= 500,
    ) ||
    typeof raw.termination_reason !== "string" ||
    raw.termination_reason.length > 80 ||
    !exactKeys(raw.attempts, [
      "logical_searches",
      "physical_searches",
      "model_calls",
    ]) ||
    !Number.isSafeInteger(raw.attempts.logical_searches) ||
    !Number.isSafeInteger(raw.attempts.physical_searches) ||
    !Number.isSafeInteger(raw.attempts.model_calls) ||
    !Number.isSafeInteger(raw.elapsed_ms) ||
    (raw.snapshot_id !== null &&
      (typeof raw.snapshot_id !== "string" || !snapshot.test(raw.snapshot_id)))
  )
    return null;
  if (
    (status === "success" || status === "partial") &&
    (raw.snapshot_id === null ||
      raw.cited_evidence_ids.length === 0 ||
      raw.cited_evidence_ids.length !== raw.evidence.length)
  )
    return null;
  if (
    (status === "no_evidence" || status === "failed" || status === "stopped") &&
    (raw.cited_evidence_ids.length !== 0 || raw.evidence.length !== 0)
  )
    return null;
  return {
    status,
    snapshotId: raw.snapshot_id as string | null,
    citedEvidenceIds: raw.cited_evidence_ids as string[],
    evidenceCount: raw.evidence.length,
  };
}

export type KnowledgeAnswerGate =
  "pending" | "grounded" | "failed" | "stopped" | "no_evidence";

export function knowledgeAnswerGate(
  taskToolCallId: string,
  taskResult: unknown,
  citations: KnowledgeCitationsV1 | null,
): KnowledgeAnswerGate {
  const outcome = parseKnowledgeTaskOutcome(taskResult);
  if (!outcome) return "pending";
  if (
    outcome.status === "failed" ||
    outcome.status === "stopped" ||
    outcome.status === "no_evidence"
  )
    return outcome.status;
  if (
    citations?.taskToolCallId !== taskToolCallId ||
    citations.snapshotId !== outcome.snapshotId ||
    citations.citations.length !== outcome.evidenceCount ||
    citations.citations.some(
      (item, index) => item.evidenceId !== outcome.citedEvidenceIds[index],
    )
  )
    return "pending";
  return "grounded";
}
