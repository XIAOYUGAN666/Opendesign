import type { ThreadMessage } from "@assistant-ui/react";
import { Client, type Thread } from "@langchain/langgraph-sdk";
import { describe, expect, test, vi } from "vitest";

import { createAgentServerThreadListAdapter } from "@/features/chat/api/agent-server-thread-list-adapter";

function thread(
  threadId: string,
  metadata: Record<string, unknown> = { owner: "local" },
): Thread {
  return {
    thread_id: threadId,
    created_at: "2026-08-04T00:00:00Z",
    updated_at: "2026-08-04T01:02:03Z",
    state_updated_at: "2026-08-04T01:02:03Z",
    metadata,
    status: "idle",
    values: {},
    interrupts: {},
  };
}

function userMessage(text: string): ThreadMessage {
  return {
    id: "message-1",
    createdAt: new Date("2026-08-04T01:00:00Z"),
    role: "user",
    content: [{ type: "text", text }],
    attachments: [],
    metadata: { custom: {} },
  };
}

function createThreadsFake(options?: {
  readonly searchResult?: Thread[];
  readonly created?: Thread;
  readonly current?: Thread;
}) {
  const client = new Client({ apiUrl: "http://127.0.0.1:2024" });
  const threads = client.threads;
  const search = vi
    .spyOn(threads, "search")
    .mockResolvedValue(options?.searchResult ?? []);
  const create = vi
    .spyOn(threads, "create")
    .mockResolvedValue(options?.created ?? thread("created-chat"));
  const get = vi
    .spyOn(threads, "get")
    .mockResolvedValue(options?.current ?? thread("current-chat"));
  const update = vi
    .spyOn(threads, "update")
    .mockResolvedValue(options?.current ?? thread("current-chat"));
  const remove = vi.spyOn(threads, "delete").mockResolvedValue();

  return { threads, search, create, get, update, remove };
}

describe("Agent Server thread list adapter", () => {
  test("lists all server threads in updated order with an opaque next cursor", async () => {
    const fake = createThreadsFake({
      searchResult: [thread("t-3"), thread("t-2"), thread("t-1")],
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads, {
      pageSize: 2,
    });

    await expect(adapter.list()).resolves.toMatchObject({
      threads: [{ remoteId: "t-3" }, { remoteId: "t-2" }],
      nextCursor: expect.any(String),
    });
    expect(fake.search).toHaveBeenCalledWith({
      limit: 3,
      offset: 0,
      sortBy: "updated_at",
      sortOrder: "desc",
    });
  });

  test("creates and fetches chat sessions with one canonical Agent Server ID", async () => {
    const fake = createThreadsFake({ created: thread("server-chat") });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await expect(adapter.initialize("local-id")).resolves.toEqual({
      remoteId: "server-chat",
      externalId: "server-chat",
    });
    await expect(adapter.fetch("current-chat")).resolves.toMatchObject({
      remoteId: "current-chat",
      externalId: "current-chat",
    });
  });

  test("rejects a create response without a usable Agent Server chat session ID", async () => {
    const fake = createThreadsFake({ created: thread("") });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await expect(adapter.initialize("local-id")).rejects.toThrow(
      "Agent Server did not return a valid chat session ID.",
    );
  });

  test("patches title and archive metadata without discarding unknown fields", async () => {
    const fake = createThreadsFake({
      current: thread("chat-1", { owner: "local", feature: "chat" }),
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await adapter.rename("chat-1", "结构方案");
    await adapter.archive("chat-1");
    await adapter.unarchive("chat-1");

    expect(fake.update).toHaveBeenNthCalledWith(1, "chat-1", {
      metadata: {
        owner: "local",
        feature: "chat",
        opendesign_title: "结构方案",
      },
    });
    expect(fake.update).toHaveBeenNthCalledWith(2, "chat-1", {
      metadata: {
        owner: "local",
        feature: "chat",
        opendesign_archived: true,
      },
    });
    expect(fake.update).toHaveBeenNthCalledWith(3, "chat-1", {
      metadata: {
        owner: "local",
        feature: "chat",
        opendesign_archived: false,
      },
    });
  });

  test("treats only a missing chat session as an already-complete deletion", async () => {
    const fake = createThreadsFake();
    fake.remove.mockRejectedValueOnce({ status: 404 });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await expect(adapter.delete("missing-chat")).resolves.toBeUndefined();

    fake.remove.mockRejectedValueOnce({ status: 500 });

    await expect(adapter.delete("failed-chat")).rejects.toEqual({
      status: 500,
    });
  });

  test("generates a deterministic title without running the model", async () => {
    const fake = createThreadsFake({
      current: thread("chat-1", { owner: "local" }),
    });
    const adapter = createAgentServerThreadListAdapter(fake.threads);

    await expect(
      adapter.generateTitle("chat-1", [userMessage("对话测试")]),
    ).resolves.toBeDefined();
    expect(fake.update).toHaveBeenCalledWith("chat-1", {
      metadata: { owner: "local", opendesign_title: "对话测试" },
    });
  });
});
