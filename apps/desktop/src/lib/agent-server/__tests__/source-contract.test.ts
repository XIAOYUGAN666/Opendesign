import {
  parseSourcePresentation,
} from "@/lib/agent-server/source-contract";

const uuid = "00000000-0000-0000-0000-000000000001";
const source = {
  sourceId: "a".repeat(64) + ":evidence",
  snapshotId: "a".repeat(64),
  evidenceKey: "evidence",
  searchToolCallId: "child-search",
  taskToolCallId: "parent-task",
  knowledgeBaseId: uuid,
  knowledgeBaseName: "KB",
  documentId: uuid,
  documentName: "Doc",
  versionId: uuid,
  pointId: uuid,
  pointKind: "text",
  pageIndex: 0,
  pageRange: null,
  excerpt: "safe",
  mimeType: null,
  hasVisual: false,
  retrievalBranches: ["text_dense"],
};
const display = {
  schemaVersion: 1,
  sourceMessageId: "actual-AI",
  sources: [source],
};

describe("optional source wire", () => {
  it("accepts multiple real task provenances and distinct snapshots", () => {
    expect(
      parseSourcePresentation({
        ...display,
        sources: [
          source,
          { ...source, taskToolCallId: "other-parent" },
          {
            ...source,
            snapshotId: "b".repeat(64),
            sourceId: "b".repeat(64) + ":evidence",
          },
        ],
      }),
    ).toBeDefined();
  });
  it.each([
    { ...display, schemaVersion: 2 },
    { ...display, sourceMessageId: "" },
    { ...display, outcome: "failed" },
    { ...display, sources: [{ ...source, snapshotId: "b".repeat(64) }] },
    { ...display, sources: [{ ...source, taskToolCallId: "" }] },
    { ...display, sources: [{ ...source, path: "private" }] },
    { ...display, sources: [{ ...source, pageRange: [2, 1] }] },
  ])("rejects wrong wire associations %p", (value) =>
    expect(parseSourcePresentation(value)).toBeUndefined(),
  );
});
