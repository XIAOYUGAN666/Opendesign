import { selectToolArtifact } from "@/lib/agent-server/tool-artifact-contract";

it("preserves unrecognized artifacts and rejects cross-call evidence", () => {
  const original = { exit_code: 0 };
  expect(selectToolArtifact(original, undefined)).toEqual({
    originalArtifact: original,
  });
  const forged = {
    kind: "file-change",
    version: 1,
    fileChange: { evidence: "available" },
    originalArtifact: original,
  };
  expect(selectToolArtifact(forged, undefined).fileChange).toBeUndefined();
});

it("accepts exact bounded per-call evidence while preserving its original artifact", () => {
  const identity = {
    threadId: "00000000-0000-0000-0000-000000000001",
    logicalRunId: "00000000-0000-0000-0000-000000000002",
    branchCheckpointId: null,
    taskToolCallId: null,
    sourceMessageId: "ai",
    toolCallId: "call",
    sandboxGeneration: 1,
  };
  const expected = { ...identity };
  const record = {
    identity,
    evidence: "available",
    operation: "edit",
    virtualPath: "/workspace/a",
    beforeText: "old",
    afterText: "new",
  };
  const artifact = {
    kind: "file-change",
    version: 1,
    fileChange: record,
    originalArtifact: { exit_code: 0 },
  };
  expect(selectToolArtifact(artifact, expected)).toEqual({
    fileChange: record,
    originalArtifact: { exit_code: 0 },
  });
  expect(
    selectToolArtifact(artifact, { ...expected, toolCallId: "other" })
      .fileChange,
  ).toBeUndefined();
  expect(selectToolArtifact(artifact, {} as never).fileChange).toBeUndefined();
  expect(
    selectToolArtifact(
      { ...artifact, fileChange: { ...record, afterText: "é".repeat(131073) } },
      expected,
    ).fileChange,
  ).toBeUndefined();
  expect(
    selectToolArtifact(
      {
        ...artifact,
        fileChange: { ...record, virtualPath: "/workspace/../private" },
      },
      expected,
    ).fileChange,
  ).toBeUndefined();
});
