import {
  knowledgeAnswerGate,
  parseKnowledgeTaskOutcome,
  parseKnowledgeCitations,
  parseKnowledgeTaskArgs,
} from "@/lib/agent-server/knowledge-research-contract";

const safeCitation = {
  evidenceId: "E1",
  knowledgeBaseId: "00000000-0000-0000-0000-000000000001",
  knowledgeBaseName: "KB",
  documentId: "00000000-0000-0000-0000-000000000002",
  documentName: "Doc",
  versionId: "00000000-0000-0000-0000-000000000003",
  pointId: "00000000-0000-0000-0000-000000000004",
  pointKind: "text",
  pageIndex: 0,
  excerpt: "safe",
  retrievalBranches: ["text_dense"],
  hasVisual: false,
};

describe("knowledge research UI contract", () => {
  it("accepts only the pinned knowledge task args", () => {
    expect(
      parseKnowledgeTaskArgs({
        description: "Q",
        subagent_type: "knowledge-researcher",
      }),
    ).toMatchObject({ subagentType: "knowledge-researcher" });
    expect(
      parseKnowledgeTaskArgs({ description: "Q", subagent_type: "other" }),
    ).toBeNull();
    expect(
      parseKnowledgeTaskArgs({
        description: "Q",
        subagent_type: "knowledge-researcher",
        scope: "all",
      }),
    ).toBeNull();
  });

  it("accepts safe exact citation data and rejects hidden fields", () => {
    const data = {
      schemaVersion: 1,
      taskToolCallId: "task-1",
      snapshotId: "a".repeat(64),
      citations: [safeCitation],
    };
    expect(parseKnowledgeCitations(data)?.citations[0]?.evidenceId).toBe("E1");
    expect(
      parseKnowledgeCitations({
        ...data,
        citations: [{ ...safeCitation, dataBase64: "secret" }],
      }),
    ).toBeNull();
    expect(
      parseKnowledgeCitations({
        ...data,
        citations: [safeCitation, safeCitation],
      }),
    ).toBeNull();
    expect(parseKnowledgeCitations({ ...data, secret: "secret" })).toBeNull();
  });

  it("accepts bounded cross-page citations but rejects inconsistent ranges", () => {
    const data = {
      schemaVersion: 1,
      taskToolCallId: "task-1",
      snapshotId: "a".repeat(64),
      citations: [{ ...safeCitation, pageIndex: 8, pageRange: [8, 9] }],
    };
    expect(parseKnowledgeCitations(data)?.citations[0]?.pageRange).toEqual([
      8, 9,
    ]);
    expect(
      parseKnowledgeCitations({
        ...data,
        citations: [{ ...safeCitation, pageIndex: 8, pageRange: [9, 8] }],
      }),
    ).toBeNull();
    expect(
      parseKnowledgeCitations({
        ...data,
        citations: [{ ...safeCitation, pageIndex: 8, pageRange: [9, 10] }],
      }),
    ).toBeNull();
  });

  it("holds live parent prose until the matching task has grounded same-message citations", () => {
    const base = {
      status: "success",
      answer: "grounded [E1]",
      cited_evidence_ids: ["E1"],
      evidence: [{ evidenceKey: "key1" }],
      limitations: [],
      termination_reason: "completed",
      snapshot_id: "a".repeat(64),
      attempts: { logical_searches: 1, physical_searches: 1, model_calls: 2 },
      elapsed_ms: 100,
    };
    const success = JSON.stringify(base);
    const citations = parseKnowledgeCitations({
      schemaVersion: 1,
      taskToolCallId: "task-1",
      snapshotId: "a".repeat(64),
      citations: [safeCitation],
    });
    expect(citations).not.toBeNull();
    expect(parseKnowledgeTaskOutcome(success)?.status).toBe("success");
    expect(knowledgeAnswerGate("task-1", success, null)).toBe("pending");
    expect(knowledgeAnswerGate("task-1", success, citations)).toBe("grounded");
    expect(knowledgeAnswerGate("other-task", success, citations)).toBe(
      "pending",
    );
    expect(
      knowledgeAnswerGate(
        "task-1",
        JSON.stringify({
          ...base,
          status: "failed",
          evidence: [],
          cited_evidence_ids: [],
          snapshot_id: null,
        }),
        null,
      ),
    ).toBe("failed");
    expect(
      knowledgeAnswerGate(
        "task-1",
        JSON.stringify({
          ...base,
          status: "no_evidence",
          evidence: [],
          cited_evidence_ids: [],
        }),
        null,
      ),
    ).toBe("no_evidence");
    expect(knowledgeAnswerGate("task-1", "not json", citations)).toBe(
      "pending",
    );
  });
});
