import type { ThreadMessage } from "@assistant-ui/react";
import { afterEach, describe, expect, test, vi } from "vitest";

import { createAgentServerClient } from "@/features/conversation/api/agent-server-client";
import {
  createAgentServerThreadListAdapter,
  type AgentServerThreads,
} from "@/features/conversation/api/agent-server-thread-list-adapter";

function serverThread(
  threadId: string,
  metadata: Record<string, unknown> = { owner: "local" },
) {
  return {
    thread_id: threadId,
    created_at: "2026-08-30T00:00:00Z",
    updated_at: "2026-08-30T01:00:00Z",
    state_updated_at: "2026-08-30T02:00:00Z",
    metadata,
    status: "idle",
    values: { messages: [] },
    interrupts: {},
  };
}

function userMessage(text: string): ThreadMessage {
  return {
    id: "user-message",
    createdAt: new Date("2026-08-30T00:00:00Z"),
    role: "user",
    content: [{ type: "text", text }],
    attachments: [],
    metadata: { custom: {} },
  };
}

function createThreadsFake(options?: {
  readonly searchResult?: unknown[];
  readonly created?: unknown;
  readonly current?: unknown;
}) {
  const search = vi.fn().mockResolvedValue(options?.searchResult ?? []);
  const create = vi
    .fn()
    .mockResolvedValue(options?.created ?? serverThread("created-thread"));
  const get = vi
    .fn()
    .mockResolvedValue(options?.current ?? serverThread("current-thread"));
  const update = vi.fn().mockResolvedValue(serverThread("current-thread"));
  const remove = vi.fn().mockResolvedValue(undefined);
  const threads = {
    search,
    create,
    get,
    update,
    delete: remove,
  } as unknown as AgentServerThreads;

  return { threads, search, create, get, update, remove };
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("Agent Server conversation client", () => {
  test("accepts only a normalized loopback HTTP API origin", () => {
    expect(() => createAgentServerClient("https://127.0.0.1:2024")).toThrow(
      "Conversation runtime configuration is invalid.",
    );
    expect(() =>
      createAgentServerClient("http://127.0.0.1:2024/threads"),
    ).toThrow("Conversation runtime configuration is invalid.");
    expect(() => createAgentServerClient("http://user@127.0.0.1:2024")).toThrow(
      "Conversation runtime configuration is invalid.",
    );
    expect(createAgentServerClient("http://localhost:2024")).toBeDefined();
  });

  test("sends thread requests only to the configured Agent Server without environment credentials", async () => {
    const requestedUrls: string[] = [];
    const requestedHeaders: Headers[] = [];
    vi.stubEnv("LANGGRAPH_API_KEY", "langgraph-secret");
    vi.stubEnv("LANGSMITH_API_KEY", "langsmith-secret");
    vi.stubEnv("LANGCHAIN_API_KEY", "langchain-secret");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        requestedUrls.push(
          typeof input === "string"
            ? input
            : input instanceof URL
              ? input.href
              : input.url,
        );
        requestedHeaders.push(
          input instanceof Request ? input.headers : new Headers(init?.headers),
        );
        return new Response("[]", {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }),
    );

    const client = createAgentServerClient("http://127.0.0.1:2024");
    await client.threads.search({ limit: 1 });

    expect(requestedUrls).toHaveLength(1);
    expect(requestedUrls[0]).toMatch(/^http:\/\/127\.0\.0\.1:2024\//u);
    expect(requestedUrls[0]).not.toContain("assistant-ui.com");
    expect(requestedUrls[0]).not.toContain(["assistant", "cloud"].join("-"));
    expect(requestedHeaders[0]?.get("x-api-key")).toBeNull();
  });
});

describe("Agent Server conversation thread adapter", () => {
  test("lists validated threads in updated order with opaque pagination", async () => {
    const fake = createThreadsFake({
      searchResult: [
        serverThread("thread-3"),
        serverThread("thread-2"),
        serverThread("thread-1"),
      ],
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads, {
      pageSize: 2,
    });

    const firstPage = await adapter.list();
    expect(firstPage).toMatchObject({
      threads: [{ remoteId: "thread-3" }, { remoteId: "thread-2" }],
      nextCursor: expect.any(String),
    });
    expect(fake.search).toHaveBeenCalledWith({
      limit: 3,
      offset: 0,
      sortBy: "updated_at",
      sortOrder: "desc",
    });

    const nextCursor = firstPage.nextCursor;
    expect(nextCursor).toEqual(expect.any(String));

    await adapter.list({ after: nextCursor });
    expect(fake.search).toHaveBeenLastCalledWith({
      limit: 3,
      offset: 2,
      sortBy: "updated_at",
      sortOrder: "desc",
    });
  });

  test.each(["", "not-a-cursor", "01", "9007199254740992", "%"])(
    "rejects the invalid pagination cursor %j",
    async (after) => {
      const fake = createThreadsFake();
      const adapter = createAgentServerThreadListAdapter(fake.threads);

      await expect(adapter.list({ after })).rejects.toThrow(
        "Conversation cursor is invalid.",
      );
      expect(fake.search).not.toHaveBeenCalled();
    },
  );

  test("rejects invalid external rows and identifiers with safe errors", async () => {
    const malformed = createThreadsFake({
      searchResult: [{ thread_id: "../unsafe" }],
    });
    const adapter = createAgentServerThreadListAdapter(malformed.threads);

    await expect(adapter.list()).rejects.toThrow(
      "Agent Server returned an invalid conversation.",
    );
    await expect(adapter.fetch("../unsafe")).rejects.toThrow(
      "Conversation identifier is invalid.",
    );
    expect(malformed.get).not.toHaveBeenCalled();
  });

  test("uses the Agent Server ID as both remote and external identity", async () => {
    const fake = createThreadsFake({
      created: serverThread("server-thread"),
      current: serverThread("server-thread"),
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await expect(adapter.initialize("local-thread")).resolves.toEqual({
      remoteId: "server-thread",
      externalId: "server-thread",
    });
    await expect(adapter.fetch("server-thread")).resolves.toMatchObject({
      remoteId: "server-thread",
      externalId: "server-thread",
    });
  });

  test("preserves unknown metadata during title and archive updates", async () => {
    const fake = createThreadsFake({
      current: serverThread("thread-1", {
        owner: "local",
        nested: { keep: true },
      }),
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await adapter.rename("thread-1", "结构方案");
    await adapter.archive("thread-1");
    await adapter.unarchive("thread-1");

    expect(fake.update).toHaveBeenNthCalledWith(1, "thread-1", {
      metadata: {
        owner: "local",
        nested: { keep: true },
        opendesign_title: "结构方案",
      },
    });
    expect(fake.update).toHaveBeenNthCalledWith(2, "thread-1", {
      metadata: {
        owner: "local",
        nested: { keep: true },
        opendesign_archived: true,
      },
    });
    expect(fake.update).toHaveBeenNthCalledWith(3, "thread-1", {
      metadata: {
        owner: "local",
        nested: { keep: true },
        opendesign_archived: false,
      },
    });
  });

  test("generates the title locally and returns an assistant stream", async () => {
    const fake = createThreadsFake({
      current: serverThread("thread-1", { owner: "local" }),
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await expect(
      adapter.generateTitle("thread-1", [userMessage("对话测试")]),
    ).resolves.toBeDefined();
    expect(fake.update).toHaveBeenCalledWith("thread-1", {
      metadata: { owner: "local", opendesign_title: "对话测试" },
    });
  });

  test("treats only a missing server thread as an idempotent delete", async () => {
    const fake = createThreadsFake();
    const adapter = createAgentServerThreadListAdapter(fake.threads);
    fake.remove.mockRejectedValueOnce({ status: 404 });

    await expect(adapter.delete("thread-1")).resolves.toBeUndefined();

    fake.remove.mockRejectedValueOnce({ status: 500 });
    await expect(adapter.delete("thread-1")).rejects.toEqual({ status: 500 });
  });
});
