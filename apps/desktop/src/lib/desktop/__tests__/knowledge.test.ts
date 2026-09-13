import {
  parseKnowledgeFileIntakeOutcome,
  pickKnowledgeFiles,
} from "@/lib/desktop/knowledge";

const ingestion = {
  id: "22222222-2222-4222-8222-222222222222",
  knowledgeBaseId: "11111111-1111-4111-8111-111111111111",
  documentId: null,
  sourceKind: "local_file",
  displayName: "guide.pdf",
  stage: "accepted",
  progress: 0,
  attempt: 1,
  segmentCount: null,
  confirmationRequired: false,
  errorCategory: null,
  createdAt: "2026-09-12T01:02:03Z",
  updatedAt: "2026-09-12T01:02:03Z",
};

describe("native knowledge picker", () => {
  test("accepts only cancelled or path-free ingestion outcomes", () => {
    expect(parseKnowledgeFileIntakeOutcome({ outcome: "cancelled" })).toEqual({
      outcome: "cancelled",
    });
    expect(
      parseKnowledgeFileIntakeOutcome({
        outcome: "accepted",
        ingestions: [ingestion],
      }),
    ).toEqual({ outcome: "accepted", ingestions: [ingestion] });
    expect(() =>
      parseKnowledgeFileIntakeOutcome({
        outcome: "accepted",
        ingestions: [{ ...ingestion, path: "C:\\secret.pdf" }],
      }),
    ).toThrow();
  });

  test("invokes only the fixed command with validated identifiers", async () => {
    const invokeImpl = jest.fn(async () => ({ outcome: "cancelled" }));
    await expect(
      pickKnowledgeFiles(
        "11111111-1111-4111-8111-111111111111",
        "33333333-3333-4333-8333-333333333333",
        { isTauriRuntime: () => true, invokeImpl },
      ),
    ).resolves.toEqual({ outcome: "cancelled" });
    expect(invokeImpl).toHaveBeenCalledWith("pick_knowledge_files", {
      knowledgeBaseId: "11111111-1111-4111-8111-111111111111",
      idempotencyKey: "33333333-3333-4333-8333-333333333333",
    });
  });
});
