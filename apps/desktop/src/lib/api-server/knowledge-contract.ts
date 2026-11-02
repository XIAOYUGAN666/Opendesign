import Ajv2020 from "ajv/dist/2020";
import schema from "./knowledge.schema.generated.json";
import type { components, operations } from "./knowledge-contract.generated";

type Schemas = components["schemas"];
export type KnowledgeBaseState = Schemas["KnowledgeBaseState"];
export type KnowledgeDocumentState = Schemas["DocumentState"];
export type KnowledgeSourceKind = Schemas["SourceKind"];
export type KnowledgeVersionState = Schemas["VersionPublishState"];
export type KnowledgeIngestionStage = Schemas["IngestionStage"];
export type KnowledgeErrorCategory = Schemas["KnowledgeErrorCategory"];
export type KnowledgeIngestionPolicy = Schemas["KnowledgeIngestionPolicyView"];
export type KnowledgeBaseSummary = Schemas["KnowledgeBaseView"];
export type KnowledgeDocumentSummary = Schemas["KnowledgeDocumentView"];
export type KnowledgeDocumentVersion = Schemas["KnowledgeDocumentVersionView"];
export type KnowledgeDocumentDetail = Schemas["KnowledgeDocumentDetailView"];
export type KnowledgeBaseDetail = Schemas["KnowledgeBaseDetailView"];
export type KnowledgeIngestion = Schemas["KnowledgeIngestionView"];
export type KnowledgeDeletion = Schemas["DeletionView"];
export type KnowledgeChunkQuery = NonNullable<
  operations["list_chunks_api_v1_knowledge_bases__knowledge_base_id__documents__document_id__chunks_get"]["parameters"]["query"]
>;
export type KnowledgeChunkPage = Schemas["KnowledgeChunkPage"];
export type KnowledgeChunkView = Schemas["KnowledgeChunkView"];
export type KnowledgeChunkContent = Schemas["KnowledgeChunkCreate"]["content"];
export type KnowledgeChunkMutationCommand =
  Schemas["KnowledgeChunkMutationCommand"];
export type KnowledgeOperationView = Schemas["KnowledgeOperationView"];
export type KnowledgeDocumentPatch = Schemas["KnowledgeDocumentPatch"];
export type KnowledgeDocumentInfo = Schemas["KnowledgeDocumentInfo"];
export type KnowledgePreviewView = Schemas["KnowledgePreviewView"];
export type KnowledgeBaseOrderView = Schemas["KnowledgeBaseOrderView"];
export type KnowledgeBaseOrderCommand = Schemas["KnowledgeBaseOrderCommand"];
export type KnowledgeDocumentBatchCommand =
  Schemas["KnowledgeDocumentBatchCommand"];
export const KNOWLEDGE_BASE_STATES = schema.components.schemas
  .KnowledgeBaseState.enum as readonly KnowledgeBaseState[];
export const KNOWLEDGE_DOCUMENT_STATES = schema.components.schemas.DocumentState
  .enum as readonly KnowledgeDocumentState[];
export const KNOWLEDGE_SOURCE_KINDS = schema.components.schemas.SourceKind
  .enum as readonly KnowledgeSourceKind[];
export const KNOWLEDGE_VERSION_STATES = schema.components.schemas
  .VersionPublishState.enum as readonly KnowledgeVersionState[];
export const KNOWLEDGE_INGESTION_STAGES = schema.components.schemas
  .IngestionStage.enum as readonly KnowledgeIngestionStage[];
export const KNOWLEDGE_ERROR_CATEGORIES = schema.components.schemas
  .KnowledgeErrorCategory.enum as readonly KnowledgeErrorCategory[];

const ajv = new Ajv2020({ strict: false });
ajv.addFormat(
  "uuid",
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu,
);
ajv.addFormat(
  "date-time",
  (value: string) =>
    !Number.isNaN(Date.parse(value)) && /(?:Z|\+00:00)$/u.test(value),
);
ajv.addSchema(schema, "knowledge-public");
const validators = new Map<string, ReturnType<typeof ajv.compile>>();
export function parseKnowledgeSchema<K extends keyof Schemas>(
  name: K,
  value: unknown,
): Schemas[K] {
  let validate = validators.get(name);
  if (!validate) {
    validate = ajv.compile({
      $ref: `knowledge-public#/components/schemas/${name}`,
    });
    validators.set(name, validate);
  }
  if (!validate(value)) throw new Error("Invalid knowledge contract");
  return value as Schemas[K];
}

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
  parseKnowledgeSchema("KnowledgeIngestionPolicyView", value);
  const item = record(
    value,
    [
      "acceptedExtensions",
      "maxFilesPerSelection",
      "maxLocalSourceBytes",
      "providerSubmissionBytes",
      "providerSubmissionPages",
      "pdfAutoSegmentation",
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
    item.pdfAutoSegmentation !== true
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
  };
}

export function parseKnowledgeBaseSummary(
  value: unknown,
): KnowledgeBaseSummary {
  parseKnowledgeSchema("KnowledgeBaseView", value);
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
  parseKnowledgeSchema("KnowledgeDocumentView", value);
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
      "enabled",
      "revision",
      "chunkCount",
      "sourceMimeType",
      "sourceSizeBytes",
      "latestIngestion",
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
    enabled: item.enabled as boolean,
    revision: integer(item.revision, 1),
    chunkCount: item.chunkCount === null ? null : integer(item.chunkCount, 0),
    sourceMimeType: item.sourceMimeType as string | null,
    sourceSizeBytes:
      item.sourceSizeBytes === null ? null : integer(item.sourceSizeBytes, 0),
    latestIngestion:
      item.latestIngestion === null
        ? null
        : parseKnowledgeIngestion(item.latestIngestion),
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
  parseKnowledgeSchema("KnowledgeDocumentVersionView", value);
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
  parseKnowledgeSchema("KnowledgeDocumentDetailView", value);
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
      "enabled",
      "revision",
      "chunkCount",
      "sourceMimeType",
      "sourceSizeBytes",
      "latestIngestion",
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
    versions: [...parseKnowledgeVersionList(item.versions)],
  };
}

export function parseKnowledgeBaseDetail(value: unknown): KnowledgeBaseDetail {
  parseKnowledgeSchema("KnowledgeBaseDetailView", value);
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
    documents: [...parseKnowledgeDocumentList(item.documents)],
  };
}

function nullableError(value: unknown): KnowledgeErrorCategory | null {
  return value === null
    ? null
    : member(value, KNOWLEDGE_ERROR_CATEGORIES, "knowledge error category");
}

export function parseKnowledgeIngestion(value: unknown): KnowledgeIngestion {
  parseKnowledgeSchema("KnowledgeIngestionView", value);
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
  if (failureStage !== (errorCategory !== null)) {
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
  parseKnowledgeSchema("DeletionView", value);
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
