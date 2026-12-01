import {
  createPluginAgentClient,
  createSubagentClient,
} from "@/features/plugins/agent-client";
const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "ui-token",
};
const identity = {
  packageId: "analysis-tools",
  sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
};
const response = (value: unknown) =>
  ({
    ok: true,
    status: 200,
    headers: { get: () => null },
    arrayBuffer: async () =>
      new TextEncoder().encode(JSON.stringify(value)).buffer,
  }) as unknown as Response;

it("reads typed knowledge task details while running and after delivery", async () => {
  const task = {
    id: crypto.randomUUID(),
    runId: crypto.randomUUID(),
    roleId: "knowledge-researcher",
    roleName: "knowledge-researcher",
    sourceName: null,
    taskName: "胶合木层板分等",
    toolCallId: "launch-knowledge",
    model: "openai:gpt-6-luna",
    reasoningEffort: "high",
    status: "running",
    startedAt: "2026-11-25T09:00:00Z",
    finishedAt: null,
    events: [],
  };
  const running = {
    task,
    messages: [{ type: "ai", tool_calls: [{ name: "read_evidence" }] }],
    interrupts: [],
    knowledgeDelivery: null,
  };
  const completed = {
    ...running,
    task: { ...task, status: "completed", finishedAt: "2026-11-25T09:01:00Z" },
    knowledgeDelivery: {
      kind: "knowledge_delivery",
      outcome: "partial",
      stop_reason: "investigation_incomplete",
      citations: [
        {
          evidence_id: "a".repeat(64),
          document_id: crypto.randomUUID(),
          knowledge_base_id: crypto.randomUUID(),
          source_revision_id: crypto.randomUUID(),
          canonical_revision_id: crypto.randomUUID(),
          chunk_id: crypto.randomUUID(),
          document_name: "胶合木设计手册（2025版）.pdf",
          start: 0,
          end: 10,
          locations: [{ kind: "page", physicalPage: 9 }],
          locators: [],
        },
      ],
    },
  };
  const fetchImpl = jest
    .fn()
    .mockResolvedValueOnce(response(running))
    .mockResolvedValueOnce(response(completed));
  const client = createSubagentClient(connection, fetchImpl);
  const threadId = crypto.randomUUID();
  await expect(client.detail(threadId, task.id)).resolves.toEqual(running);
  await expect(client.detail(threadId, task.id)).resolves.toEqual(completed);
});
it("forwards the read-only end-task AbortSignal", async () => {
  const threadId = crypto.randomUUID();
  const controller = new AbortController();
  const fetchImpl = jest
    .fn()
    .mockResolvedValue(
      response({ threadId, result: null, continuation: null }),
    );
  await createPluginAgentClient(connection, fetchImpl).readEndTask(
    threadId,
    controller.signal,
  );
  expect(fetchImpl).toHaveBeenCalledWith(
    `${connection.agentServerUrl}/threads/${threadId}/execution/end`,
    expect.objectContaining({ signal: controller.signal }),
  );
});
it("reads the existing end intent without submitting or generating a request", async () => {
  const threadId = crypto.randomUUID();
  const continuation = {
    threadId,
    checkpointId: "accepted-checkpoint",
    interruptIds: ["pending"],
    requestId: crypto.randomUUID(),
  };
  const body = {
    threadId,
    result: { threadId, requestId: continuation.requestId, status: "ending" },
    continuation,
  };
  const fetchImpl = jest.fn().mockResolvedValue(response(body));
  const client = createPluginAgentClient(connection, fetchImpl);
  await expect(client.readEndTask(threadId)).resolves.toEqual(body);
  expect(fetchImpl).toHaveBeenCalledTimes(1);
  expect(fetchImpl).toHaveBeenCalledWith(
    `${connection.agentServerUrl}/threads/${threadId}/execution/end`,
    expect.objectContaining({ cache: "no-store", redirect: "error" }),
  );
  expect(fetchImpl.mock.calls[0][1]).not.toHaveProperty("body");
});
it("rejects contradictory end recovery state and unsafe Thread before dispatch", async () => {
  const threadId = crypto.randomUUID();
  const requestId = crypto.randomUUID();
  const continuation = {
    threadId,
    requestId,
    checkpointId: "checkpoint",
    interruptIds: ["interrupt"],
  };
  const valid = {
    threadId,
    result: { threadId, requestId, status: "ending" },
    continuation,
  };
  const fetchImpl = jest.fn();
  const client = createPluginAgentClient(connection, fetchImpl);
  await expect(client.readEndTask("../private")).rejects.toEqual({
    category: "contractViolation",
  });
  expect(fetchImpl).not.toHaveBeenCalled();
  for (const invalid of [
    { ...valid, threadId: crypto.randomUUID() },
    { ...valid, result: null },
    { ...valid, continuation: null },
    {
      ...valid,
      continuation: { ...continuation, requestId: crypto.randomUUID() },
    },
    {
      ...valid,
      continuation: { ...continuation, threadId: crypto.randomUUID() },
    },
    { ...valid, result: { ...valid.result, status: "externalResultUnknown" } },
    { ...valid, result: { ...valid.result, status: "ended" } },
  ]) {
    fetchImpl.mockResolvedValue(response(invalid));
    await expect(client.readEndTask(threadId)).rejects.toEqual({
      category: "contractViolation",
    });
  }
});
it("checks exact end-task response identity", async () => {
  const intent = {
    threadId: crypto.randomUUID(),
    checkpointId: "checkpoint",
    interruptIds: ["one", "two"],
    requestId: crypto.randomUUID(),
  };
  const fetchImpl = jest.fn().mockResolvedValue(
    response({
      threadId: intent.threadId,
      requestId: intent.requestId,
      status: "ending",
    }),
  );
  const client = createPluginAgentClient(connection, fetchImpl);
  await expect(client.endTask(intent)).resolves.toMatchObject({
    status: "ending",
  });
  fetchImpl.mockResolvedValue(
    response({
      threadId: intent.threadId,
      requestId: crypto.randomUUID(),
      status: "ended",
    }),
  );
  await expect(client.endTask(intent)).rejects.toEqual({
    category: "contractViolation",
  });
});
