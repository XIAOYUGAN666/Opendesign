export const KNOWLEDGE_BASE_STATES = [
  "active",
  "deleting",
  "delete_failed",
  "deleted",
] as const;
export const KNOWLEDGE_DOCUMENT_STATES = [
  "processing",
  "active",
  "failed",
  "deleting",
  "delete_failed",
  "deleted",
] as const;
export const KNOWLEDGE_SOURCE_KINDS = [
  "local_file",
  "direct_file_url",
  "web_page",
] as const;
export const KNOWLEDGE_VERSION_STATES = [
  "pending",
  "published",
  "superseded",
  "failed",
] as const;
export const KNOWLEDGE_INGESTION_STAGES = [
  "accepted",
  "staged",
  "awaiting_confirmation",
  "source_prepared",
  "mineru_submitted",
  "mineru_processing",
  "artifacts_saved",
  "normalized",
  "chunked",
  "embedded",
  "qdrant_staged",
  "coverage_verified",
  "published",
  "duplicate",
  "action_required",
  "retryable_failed",
  "terminal_failed",
] as const;
export const KNOWLEDGE_ERROR_CATEGORIES = [
  "unsupported_file_type",
  "file_too_large",
  "file_empty",
  "file_unreadable",
  "file_changed_during_copy",
  "source_exceeds_local_limit",
  "insufficient_storage",
  "duplicate_content",
  "pdf_segment_failed",
  "pdf_single_page_too_large",
  "oversize_requires_pdf",
  "url_invalid",
  "url_not_public",
  "url_redirect_rejected",
  "url_download_too_large",
  "webpage_fetch_failed",
  "webpage_output_incomplete",
  "mineru_auth_failed",
  "mineru_rate_limited",
  "mineru_unavailable",
  "mineru_parse_failed",
  "mineru_output_invalid",
  "mineru_output_unsupported",
  "artifact_integrity_failed",
  "openai_auth_failed",
  "openai_rate_limited",
  "openai_unavailable",
  "openrouter_auth_failed",
  "openrouter_rate_limited",
  "openrouter_unavailable",
  "openrouter_batch_failed",
  "visual_embedding_failed",
  "qdrant_unavailable",
  "qdrant_schema_mismatch",
  "qdrant_write_failed",
  "coverage_incomplete",
  "delete_incomplete",
] as const;

export type KnowledgeBaseState = (typeof KNOWLEDGE_BASE_STATES)[number];
export type KnowledgeDocumentState = (typeof KNOWLEDGE_DOCUMENT_STATES)[number];
export type KnowledgeSourceKind = (typeof KNOWLEDGE_SOURCE_KINDS)[number];
export type KnowledgeVersionState = (typeof KNOWLEDGE_VERSION_STATES)[number];
export type KnowledgeIngestionStage =
  (typeof KNOWLEDGE_INGESTION_STAGES)[number];
export type KnowledgeErrorCategory =
  (typeof KNOWLEDGE_ERROR_CATEGORIES)[number];

export type KnowledgeIngestionPolicy = {
  readonly acceptedExtensions: readonly string[];
  readonly maxFilesPerSelection: 20;
  readonly maxLocalSourceBytes: number;
  readonly providerSubmissionBytes: number;
  readonly providerSubmissionPages: number;
  readonly pdfAutoSegmentation: true;
  readonly segmentConfirmationThreshold: 5;
};
export type KnowledgeBaseSummary = {
  readonly id: string;
  readonly name: string;
  readonly description: string | null;
  readonly sortOrder: number;
  readonly state: KnowledgeBaseState;
  readonly documentCount: number;
  readonly processingCount: number;
  readonly failedCount: number;
  readonly createdAt: string;
  readonly updatedAt: string;
};
export type KnowledgeDocumentSummary = {
  readonly id: string;
  readonly knowledgeBaseId: string;
  readonly sourceKind: KnowledgeSourceKind;
  readonly displayName: string;
  readonly displayUrl: string | null;
  readonly currentVersionId: string | null;
  readonly state: KnowledgeDocumentState;
  readonly createdAt: string;
  readonly updatedAt: string;
};
export type KnowledgeDocumentVersion = {
  readonly id: string;
  readonly versionNumber: number;
  readonly sourceMimeType: string;
  readonly sourceSizeBytes: number;
  readonly segmented: boolean;
  readonly segmentCount: number;
  readonly blockCount: number;
  readonly chunkCount: number;
  readonly pointCount: number;
  readonly publishState: KnowledgeVersionState;
  readonly createdAt: string;
  readonly publishedAt: string | null;
};
export type KnowledgeDocumentDetail = KnowledgeDocumentSummary & {
  readonly versions: readonly KnowledgeDocumentVersion[];
};
export type KnowledgeBaseDetail = KnowledgeBaseSummary & {
  readonly documents: readonly KnowledgeDocumentSummary[];
};
export type KnowledgeIngestion = {
  readonly id: string;
  readonly knowledgeBaseId: string;
  readonly documentId: string | null;
  readonly sourceKind: KnowledgeSourceKind;
  readonly displayName: string;
  readonly stage: KnowledgeIngestionStage;
  readonly progress: number;
  readonly attempt: number;
  readonly segmentCount: number | null;
  readonly confirmationRequired: boolean;
  readonly errorCategory: KnowledgeErrorCategory | null;
  readonly createdAt: string;
  readonly updatedAt: string;
};
export type KnowledgeDeletion = {
  readonly id: string;
  readonly knowledgeBaseId: string;
  readonly documentId: string | null;
  readonly state: "deleting" | "delete_failed" | "deleted";
  readonly errorCategory: KnowledgeErrorCategory | null;
  readonly createdAt: string;
  readonly updatedAt: string;
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const UTC_TIMESTAMP_PATTERN = /(?:Z|\+00:00)$/u;
const EXTENSION_PATTERN = /^\.[a-z0-9]{1,15}$/u;

function record(value: unknown, keys: readonly string[], label: string) {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error(`Invalid ${label}`);
  }
  const candidate = value as Record<string, unknown>;
  const actual = Object.keys(candidate).sort();
  const expected = [...keys].sort();
  if (
    actual.length !== expected.length ||
    actual.some((key, index) => key !== expected[index])
  ) {
    throw new Error(`Invalid ${label}`);
  }
  return candidate;
}

function member<T extends string>(
  value: unknown,
  values: readonly T[],
  label: string,
): T {
  if (typeof value !== "string" || !values.includes(value as T)) {
    throw new Error(`Invalid ${label}`);
  }
  return value as T;
}

export function assertKnowledgeId(value: string): string {
  if (!UUID_PATTERN.test(value)) throw new Error("Invalid knowledge id");
  return value;
}

function id(value: unknown, label: string): string {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    throw new Error(`Invalid ${label}`);
  }
  return value;
}
function nullableId(value: unknown, label: string): string | null {
  return value === null ? null : id(value, label);
}
function utc(value: unknown, label: string): string {
  if (
    typeof value !== "string" ||
    !UTC_TIMESTAMP_PATTERN.test(value) ||
    Number.isNaN(Date.parse(value))
  ) {
    throw new Error(`Invalid ${label}`);
  }
  return value;
}
function integer(value: unknown, min: number, max = Number.MAX_SAFE_INTEGER) {
  if (
    !Number.isSafeInteger(value) ||
    (value as number) < min ||
    (value as number) > max
  ) {
    throw new Error("Invalid bounded integer");
  }
  return value as number;
}
function text(value: unknown, min: number, max: number, label: string) {
  if (
    typeof value !== "string" ||
    value.length < min ||
    value.length > max ||
    value.trim() !== value ||
    /[\r\n\0]/u.test(value)
  ) {
    throw new Error(`Invalid ${label}`);
  }
  return value;
}

export function parseKnowledgeIngestionPolicy(
  value: unknown,
): KnowledgeIngestionPolicy {
  const item = record(
    value,
    [
      "acceptedExtensions",
      "maxFilesPerSelection",
      "maxLocalSourceBytes",
      "providerSubmissionBytes",
      "providerSubmissionPages",
      "pdfAutoSegmentation",
      "segmentConfirmationThreshold",
    ],
    "knowledge ingestion policy",
  );
  if (!Array.isArray(item.acceptedExtensions)) {
    throw new Error("Invalid knowledge ingestion policy");
  }
  const acceptedExtensions = item.acceptedExtensions;
  if (
    acceptedExtensions.length === 0 ||
    acceptedExtensions.length > 64 ||
    acceptedExtensions.some(
      (extension) =>
        typeof extension !== "string" || !EXTENSION_PATTERN.test(extension),
    ) ||
    acceptedExtensions.some(
      (extension, index) =>
        index > 0 && acceptedExtensions[index - 1] >= extension,
    ) ||
    item.maxFilesPerSelection !== 20 ||
    item.pdfAutoSegmentation !== true ||
    item.segmentConfirmationThreshold !== 5
  ) {
    throw new Error("Invalid knowledge ingestion policy");
  }
  return {
    acceptedExtensions: [...acceptedExtensions] as string[],
    maxFilesPerSelection: 20,
    maxLocalSourceBytes: integer(item.maxLocalSourceBytes, 1),
    providerSubmissionBytes: integer(item.providerSubmissionBytes, 1),
    providerSubmissionPages: integer(item.providerSubmissionPages, 1),
    pdfAutoSegmentation: true,
    segmentConfirmationThreshold: 5,
  };
}

export function parseKnowledgeBaseSummary(
  value: unknown,
): KnowledgeBaseSummary {
  const item = record(
    value,
    [
      "id",
      "name",
      "description",
      "sortOrder",
      "state",
      "documentCount",
      "processingCount",
      "failedCount",
      "createdAt",
      "updatedAt",
    ],
    "knowledge base",
  );
  return {
    id: id(item.id, "knowledge base id"),
    name: text(item.name, 1, 120, "knowledge base name"),
    description:
      item.description === null
        ? null
        : text(item.description, 0, 1000, "knowledge base description"),
    sortOrder: integer(item.sortOrder, 0),
    state: member(item.state, KNOWLEDGE_BASE_STATES, "knowledge base state"),
    documentCount: integer(item.documentCount, 0),
    processingCount: integer(item.processingCount, 0),
    failedCount: integer(item.failedCount, 0),
    createdAt: utc(item.createdAt, "createdAt"),
    updatedAt: utc(item.updatedAt, "updatedAt"),
  };
}

export function parseKnowledgeBaseList(
  value: unknown,
): readonly KnowledgeBaseSummary[] {
  if (!Array.isArray(value)) throw new Error("Invalid knowledge base list");
  return value.map(parseKnowledgeBaseSummary);
}

export function parseKnowledgeDocumentSummary(
  value: unknown,
): KnowledgeDocumentSummary {
  const item = record(
    value,
    [
      "id",
      "knowledgeBaseId",
      "sourceKind",
      "displayName",
      "displayUrl",
      "currentVersionId",
      "state",
      "createdAt",
      "updatedAt",
    ],
    "knowledge document",
  );
  return {
    id: id(item.id, "document id"),
    knowledgeBaseId: id(item.knowledgeBaseId, "knowledge base id"),
    sourceKind: member(item.sourceKind, KNOWLEDGE_SOURCE_KINDS, "source kind"),
    displayName: text(item.displayName, 1, 255, "display name"),
    displayUrl:
      item.displayUrl === null
        ? null
        : text(item.displayUrl, 1, 2048, "display URL"),
    currentVersionId: nullableId(item.currentVersionId, "version id"),
    state: member(item.state, KNOWLEDGE_DOCUMENT_STATES, "document state"),
    createdAt: utc(item.createdAt, "createdAt"),
    updatedAt: utc(item.updatedAt, "updatedAt"),
  };
}

export function parseKnowledgeDocumentList(
  value: unknown,
): readonly KnowledgeDocumentSummary[] {
  if (!Array.isArray(value)) throw new Error("Invalid document list");
  return value.map(parseKnowledgeDocumentSummary);
}

export function parseKnowledgeVersion(
  value: unknown,
): KnowledgeDocumentVersion {
  const item = record(
    value,
    [
      "id",
      "versionNumber",
      "sourceMimeType",
      "sourceSizeBytes",
      "segmented",
      "segmentCount",
      "blockCount",
      "chunkCount",
      "pointCount",
      "publishState",
      "createdAt",
      "publishedAt",
    ],
    "knowledge version",
  );
  const publishState = member(
    item.publishState,
    KNOWLEDGE_VERSION_STATES,
    "publish state",
  );
  const publishedAt =
    item.publishedAt === null ? null : utc(item.publishedAt, "publishedAt");
  if (
    (publishState === "published" || publishState === "superseded") !==
    (publishedAt !== null)
  ) {
    throw new Error("Invalid knowledge version publish state");
  }
  if (typeof item.segmented !== "boolean")
    throw new Error("Invalid segmented flag");
  return {
    id: id(item.id, "version id"),
    versionNumber: integer(item.versionNumber, 1),
    sourceMimeType: text(item.sourceMimeType, 1, 255, "source MIME type"),
    sourceSizeBytes: integer(item.sourceSizeBytes, 0),
    segmented: item.segmented,
    segmentCount: integer(item.segmentCount, 0),
    blockCount: integer(item.blockCount, 0),
    chunkCount: integer(item.chunkCount, 0),
    pointCount: integer(item.pointCount, 0),
    publishState,
    createdAt: utc(item.createdAt, "createdAt"),
    publishedAt,
  };
}

export function parseKnowledgeVersionList(
  value: unknown,
): readonly KnowledgeDocumentVersion[] {
  if (!Array.isArray(value)) throw new Error("Invalid version list");
  return value.map(parseKnowledgeVersion);
}

export function parseKnowledgeDocumentDetail(
  value: unknown,
): KnowledgeDocumentDetail {
  const item = record(
    value,
    [
      "id",
      "knowledgeBaseId",
      "sourceKind",
      "displayName",
      "displayUrl",
      "currentVersionId",
      "state",
      "createdAt",
      "updatedAt",
      "versions",
    ],
    "knowledge document detail",
  );
  return {
    ...parseKnowledgeDocumentSummary(
      Object.fromEntries(
        Object.entries(item).filter(([key]) => key !== "versions"),
      ),
    ),
    versions: parseKnowledgeVersionList(item.versions),
  };
}

export function parseKnowledgeBaseDetail(value: unknown): KnowledgeBaseDetail {
  const item = record(
    value,
    [
      "id",
      "name",
      "description",
      "sortOrder",
      "state",
      "documentCount",
      "processingCount",
      "failedCount",
      "createdAt",
      "updatedAt",
      "documents",
    ],
    "knowledge base detail",
  );
  return {
    ...parseKnowledgeBaseSummary(
      Object.fromEntries(
        Object.entries(item).filter(([key]) => key !== "documents"),
      ),
    ),
    documents: parseKnowledgeDocumentList(item.documents),
  };
}

function nullableError(value: unknown): KnowledgeErrorCategory | null {
  return value === null
    ? null
    : member(value, KNOWLEDGE_ERROR_CATEGORIES, "knowledge error category");
}

export function parseKnowledgeIngestion(value: unknown): KnowledgeIngestion {
  const item = record(
    value,
    [
      "id",
      "knowledgeBaseId",
      "documentId",
      "sourceKind",
      "displayName",
      "stage",
      "progress",
      "attempt",
      "segmentCount",
      "confirmationRequired",
      "errorCategory",
      "createdAt",
      "updatedAt",
    ],
    "knowledge ingestion",
  );
  const stage = member(
    item.stage,
    KNOWLEDGE_INGESTION_STAGES,
    "ingestion stage",
  );
  const errorCategory = nullableError(item.errorCategory);
  const failureStage = [
    "duplicate",
    "action_required",
    "retryable_failed",
    "terminal_failed",
  ].includes(stage);
  if (
    typeof item.confirmationRequired !== "boolean" ||
    item.confirmationRequired !== (stage === "awaiting_confirmation") ||
    failureStage !== (errorCategory !== null)
  ) {
    throw new Error("Invalid ingestion state combination");
  }
  const progress = integer(item.progress, 0, 100);
  if ((stage === "published" || stage === "duplicate") && progress !== 100)
    throw new Error("Invalid terminal progress");
  return {
    id: id(item.id, "ingestion id"),
    knowledgeBaseId: id(item.knowledgeBaseId, "knowledge base id"),
    documentId: nullableId(item.documentId, "document id"),
    sourceKind: member(item.sourceKind, KNOWLEDGE_SOURCE_KINDS, "source kind"),
    displayName: text(item.displayName, 1, 255, "display name"),
    stage,
    progress,
    attempt: integer(item.attempt, 1),
    segmentCount:
      item.segmentCount === null ? null : integer(item.segmentCount, 0),
    confirmationRequired: item.confirmationRequired,
    errorCategory,
    createdAt: utc(item.createdAt, "createdAt"),
    updatedAt: utc(item.updatedAt, "updatedAt"),
  };
}

export function parseKnowledgeIngestionList(
  value: unknown,
): readonly KnowledgeIngestion[] {
  if (!Array.isArray(value)) throw new Error("Invalid ingestion list");
  return value.map(parseKnowledgeIngestion);
}

export function parseDeletion(value: unknown): KnowledgeDeletion {
  const item = record(
    value,
    [
      "id",
      "knowledgeBaseId",
      "documentId",
      "state",
      "errorCategory",
      "createdAt",
      "updatedAt",
    ],
    "knowledge deletion",
  );
  const state = member(
    item.state,
    ["deleting", "delete_failed", "deleted"] as const,
    "deletion state",
  );
  const errorCategory = nullableError(item.errorCategory);
  if ((state === "delete_failed") !== (errorCategory !== null))
    throw new Error("Invalid deletion state combination");
  return {
    id: id(item.id, "deletion id"),
    knowledgeBaseId: id(item.knowledgeBaseId, "knowledge base id"),
    documentId: nullableId(item.documentId, "document id"),
    state,
    errorCategory,
    createdAt: utc(item.createdAt, "createdAt"),
    updatedAt: utc(item.updatedAt, "updatedAt"),
  };
}
