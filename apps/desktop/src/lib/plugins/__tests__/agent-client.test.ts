import { createPluginAgentClient } from "@/lib/plugins/agent-client";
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
    `${connection.agentServerUrl}/plugin-runtime/threads/${threadId}/end`,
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
    `${connection.agentServerUrl}/plugin-runtime/threads/${threadId}/end`,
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
it("loads signed package tools without an attached Provider", async () => {
  const body = {
    schemaVersion: 2,
    identity,
    revision: 4,
    toolCatalogDigest: `sha256:${"a".repeat(64)}`,
    tools: [],
    activeThreadIds: [crypto.randomUUID()],
  };
  const fetchImpl = jest.fn().mockResolvedValue(response(body));
  await expect(
    createPluginAgentClient(connection, fetchImpl).tools("analysis-tools"),
  ).resolves.toEqual(body);
  expect(fetchImpl).toHaveBeenCalledWith(
    expect.stringContaining("/packages/analysis-tools/tools"),
    expect.objectContaining({ cache: "no-store", redirect: "error" }),
  );
});
it("accepts 64 safe thread hints and rejects malformed or oversized projections", async () => {
  const body = {
    schemaVersion: 2,
    identity,
    revision: 1,
    toolCatalogDigest: `sha256:${"a".repeat(64)}`,
    tools: [],
    activeThreadIds: Array.from({ length: 64 }, () => crypto.randomUUID()),
  };
  const fetchImpl = jest.fn().mockResolvedValue(response(body));
  const client = createPluginAgentClient(connection, fetchImpl);
  await expect(client.tools(identity.packageId)).resolves.toEqual(body);
  for (const unsafe of [
    { ...body, activeThreadIds: ["C:/private/thread"] },
    {
      ...body,
      activeThreadIds: [...body.activeThreadIds, crypto.randomUUID()],
    },
    { ...body, identity: { ...identity, packageId: "other-package" } },
    {
      ...body,
      identity: { ...identity, sourceIdentity: "github:other/source" },
    },
    { ...body, bearerToken: "private-token" },
  ]) {
    fetchImpl.mockResolvedValue(response(unsafe));
    await expect(client.tools(identity.packageId)).rejects.toEqual({
      category: "contractViolation",
    });
  }
});
it("rejects a package mismatch and unsafe end intent before dispatch", async () => {
  const fetchImpl = jest
    .fn()
    .mockResolvedValue(
      response({ schemaVersion: 2, identity, revision: 1, tools: [] }),
    );
  const client = createPluginAgentClient(connection, fetchImpl);
  await expect(client.preferences("other-package")).rejects.toEqual({
    category: "contractViolation",
  });
  fetchImpl.mockClear();
  await expect(
    client.endTask({
      threadId: "invalid",
      checkpointId: "c",
      interruptIds: [],
      requestId: "r",
      goto: "unsafe",
    } as never),
  ).rejects.toEqual({ category: "contractViolation" });
  expect(fetchImpl).not.toHaveBeenCalled();
});

it.each(["disabled", "ask", "allow"] as const)(
  "writes the %s permission using exact semantic identity",
  async (permission) => {
    const update = {
      identity,
      expectedRevision: 2,
      tools: [
        {
          nativeToolName: "inspect",
          semanticFingerprint: `sha256:${"b".repeat(64)}`,
          permission,
        },
      ],
    };
    const result = {
      identity,
      schemaVersion: 2,
      revision: 3,
      tools: update.tools,
    };
    const fetchImpl = jest.fn().mockResolvedValue(response(result));
    await expect(
      createPluginAgentClient(connection, fetchImpl).updatePreferences(
        identity.packageId,
        update,
      ),
    ).resolves.toEqual(result);
    expect(fetchImpl).toHaveBeenCalledWith(
      expect.stringContaining("/packages/analysis-tools/tool-preferences"),
      expect.objectContaining({ method: "PUT", body: JSON.stringify(update) }),
    );
  },
);
it("rejects obsolete permission payloads without an HTTP call", async () => {
  const fetchImpl = jest.fn();
  await expect(
    createPluginAgentClient(connection, fetchImpl).updatePreferences(
      identity.packageId,
      {
        identity,
        expectedRevision: 2,
        tools: [
          {
            nativeToolName: "inspect",
            enabled: true,
            approval: "always_allow",
          },
        ],
      } as never,
    ),
  ).rejects.toEqual({ category: "contractViolation" });
  expect(fetchImpl).not.toHaveBeenCalled();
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
it("bounds responses and hides raw HTTP failures", async () => {
  const fetchImpl = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    headers: { get: () => String(4 * 1024 * 1024 + 1) },
  });
  await expect(
    createPluginAgentClient(connection, fetchImpl).tools(identity.packageId),
  ).rejects.toEqual({ category: "contractViolation" });
  fetchImpl.mockRejectedValue(new Error("credential/raw/path"));
  await expect(
    createPluginAgentClient(connection, fetchImpl).tools(identity.packageId),
  ).rejects.toEqual({ category: "agentUnavailable" });
});
