import {
  summarizeToolGroup,
  toolGroupKey,
} from "@/components/assistant-ui/elements/tool-ui/tool-presentation";
it("aggregates every call, not just the last, with ordered deduplication", () => {
  const parts = [
    {
      toolName: "read_file",
      args: {},
      status: { type: "complete" },
      isError: true,
    },
    { toolName: "execute", args: {}, status: { type: "running" } },
    { toolName: "read_file", args: {}, status: { type: "complete" } },
  ];
  expect(summarizeToolGroup(parts, { liveRunning: true })).toMatchObject({
    title: "读取文件、运行命令",
    failedCount: 1,
    liveRunning: true,
  });
});
it("keeps pending and cancellation visible rather than describing them as success", () => {
  const summary = summarizeToolGroup(
    [
      { toolName: "edit_file", status: { type: "complete" }, isError: true },
      { toolName: "execute", status: { type: "requires-action" } },
      {
        toolName: "read_file",
        status: { type: "incomplete", reason: "cancelled" },
      },
    ],
    { liveRunning: false },
  );
  expect(summary).toMatchObject({
    title: "编辑文件、运行命令、读取文件",
    failedCount: 1,
    waitingCount: 1,
    cancelledCount: 1,
    liveRunning: false,
  });
  expect(summary.stateLabel).toContain("1 项待审批");
  expect(summary.stateLabel).toContain("1 项取消");
});
it("retains separate MCP source identities even when package IDs are equal", () => {
  const descriptors = [
    {
      toolCallId: "a",
      adapterToolName: "first",
      packageId: "docs",
      sourceIdentity: "one",
      nativeToolName: "search",
      title: "Search",
    },
    {
      toolCallId: "b",
      adapterToolName: "second",
      packageId: "docs",
      sourceIdentity: "two",
      nativeToolName: "search",
      title: "Search",
    },
  ];
  const summary = summarizeToolGroup(
    descriptors.map((d) => ({
      toolName: d.adapterToolName,
      toolCallId: d.toolCallId,
      status: { type: "complete" },
    })),
    { descriptors },
  );
  expect(summary.title).toBe("使用了 docs (one)、使用了 docs (two)");
});
it("never keys manual choices by transport identity or array length", () => {
  const base = {
    threadId: "t",
    logicalRunId: "r",
    sourceMessageId: "s",
    firstToolCallId: "c",
    branchCheckpointId: null,
    taskToolCallId: null,
  };
  expect(toolGroupKey(base)).not.toBe(
    toolGroupKey({ ...base, branchCheckpointId: "fork" }),
  );
});
