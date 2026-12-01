import {
  parseDeletion,
  parseKnowledgeBaseDetail,
  parseKnowledgeBaseList,
  parseKnowledgeDocumentDetail,
  parseKnowledgeIngestion,
  parseKnowledgeIngestionPolicy,
  parseKnowledgeVersionList,
} from "@/features/knowledge/knowledge-contract";

const id = "11111111-1111-4111-8111-111111111111";
const id2 = "22222222-2222-4222-8222-222222222222";
const timestamp = "2026-09-12T01:02:03Z";

const document = {
  id: id2,
  knowledgeBaseId: id,
  sourceKind: "local_file",
  displayName: "guide.pdf",
  displayUrl: null,
  currentVersionId: null,
  indexCoverage: null,
  state: "processing",
  enabled: true,
  revision: 1,
  chunkCount: null,
  sourceMimeType: "application/pdf",
  sourceSizeBytes: 2048,
  latestIngestion: null,
  createdAt: timestamp,
  updatedAt: timestamp,
};
const base = {
  id,
  name: "Engineering",
  description: null,
  sortOrder: 0,
  state: "active",
  documentCount: 1,
  processingCount: 1,
  failedCount: 0,
  createdAt: timestamp,
  updatedAt: timestamp,
};
const ingestion = {
  id: id2,
  knowledgeBaseId: id,
  documentId: null,
  sourceKind: "local_file",
  displayName: "guide.pdf",
  stage: "accepted",
  progress: 0,
  attempt: 1,
  segmentCount: null,
  errorCategory: null,
  createdAt: timestamp,
  updatedAt: timestamp,
};

describe("knowledge public contracts", () => {
  test("rejects retired confirmation fields", () => {
    expect(() => parseKnowledgeIngestion(ingestion)).not.toThrow();
    expect(() =>
      parseKnowledgeIngestion({ ...ingestion, confirmationRequired: false }),
    ).toThrow();
    expect(() =>
      parseKnowledgeIngestion({ ...ingestion, stage: "awaiting_confirmation" }),
    ).toThrow();
  });
  test("parses exact policy, catalog and detail DTOs", () => {
    expect(
      parseKnowledgeIngestionPolicy({
        formats: [
          {
            extension: ".pdf",
            mimeType: "application/pdf",
            parserRoute: "vlm",
            nativeLocationKind: "page",
            visualCapability: "page_and_region",
          },
        ],
        maxFilesPerSelection: 20,
        maxLocalSourceBytes: 1024,
        providerSubmissionBytes: 512,
        providerSubmissionPages: 100,
        pdfAutoSegmentation: true,
      }),
    ).toMatchObject({ maxFilesPerSelection: 20 });
    expect(parseKnowledgeBaseList([base])).toEqual([base]);
    expect(
      parseKnowledgeBaseDetail({ ...base, documents: [document] }),
    ).toEqual({ ...base, documents: [document] });
  });

  test("keeps the configured and published templates distinct in the file list", () => {
    const configured = { ...base, chunkTemplate: "laws" };
    const row = {
      ...document,
      effectiveTemplate: "manual",
      publishedTemplate: "general",
    };
    expect(parseKnowledgeBaseList([configured])).toEqual([configured]);
    expect(
      parseKnowledgeBaseDetail({ ...configured, documents: [row] }),
    ).toEqual({ ...configured, documents: [row] });
  });

  test("parses document versions, ingestion and deletion states", () => {
    const version = {
      id: id2,
      versionNumber: 1,
      sourceRevisionId: id,
      sourceSha256: "a".repeat(64),
      canonicalManifestSha256: "b".repeat(64),
      parserVersion: "mineru-cloud-v1",
      normalizerVersion: "canonical-v1",
      sourceMimeType: "application/pdf",
      sourceSizeBytes: 12,
      segmented: false,
      segmentCount: 0,
      blockCount: 2,
      chunkCount: 2,
      pointCount: 2,
      publishState: "published",
      createdAt: timestamp,
      publishedAt: timestamp,
    };
    expect(
      parseKnowledgeDocumentDetail({ ...document, versions: [version] }),
    ).toEqual({ ...document, versions: [version] });
    expect(parseKnowledgeVersionList([version])).toEqual([version]);
    expect(
      parseKnowledgeVersionList([{ ...version, pointCount: null }])[0]
        .pointCount,
    ).toBeNull();
    expect(parseKnowledgeIngestion(ingestion)).toEqual(ingestion);
    expect(
      parseDeletion({
        id: id2,
        knowledgeBaseId: id,
        documentId: null,
        state: "deleting",
        errorCategory: null,
        createdAt: timestamp,
        updatedAt: timestamp,
      }),
    ).toMatchObject({ state: "deleting" });
  });

  test.each([
    { ...base, canonicalRoot: "C:\\secret" },
    { ...base, state: "unknown" },
    { ...base, createdAt: "2026-09-12T01:02:03+08:00" },
    { ...base, documentCount: -1 },
  ])("rejects unsafe or invalid base payload %#", (value) => {
    expect(() => parseKnowledgeBaseList([value])).toThrow();
  });

  test("rejects invalid state-dependent ingestion combinations", () => {
    expect(() =>
      parseKnowledgeIngestion({ ...ingestion, confirmationRequired: true }),
    ).toThrow();
    expect(() =>
      parseKnowledgeIngestion({
        ...ingestion,
        stage: "awaiting_confirmation",
        confirmationRequired: false,
      }),
    ).toThrow();
    expect(() =>
      parseKnowledgeIngestion({
        ...ingestion,
        stage: "retryable_failed",
        errorCategory: null,
      }),
    ).toThrow();
    expect(() =>
      parseKnowledgeIngestion({ ...ingestion, provider: "openrouter" }),
    ).toThrow();
  });
});
