import { describe, expect, it, vi } from "vitest";
import {
  OPENDESIGN_THREAD_METADATA_KEY,
  createLangGraphThreadListAdapter,
  type LangGraphThreadListClient,
} from "@/assistant/langGraphThreadListAdapter";

function langGraphThread({
  createdAt = "2026-07-01T08:00:00.000Z",
  metadata = {},
  stateUpdatedAt,
  threadId,
  updatedAt = "2026-07-01T09:00:00.000Z",
}: {
  createdAt?: string;
  metadata?: Record<string, unknown> | null;
  stateUpdatedAt?: string;
  threadId: string;
  updatedAt?: string;
}) {
  return {
    created_at: createdAt,
    metadata,
    state_updated_at: stateUpdatedAt,
    thread_id: threadId,
    updated_at: updatedAt,
  };
}

function createClient({
  createdThread = langGraphThread({ threadId: "created-thread" }),
  fetchedThread = langGraphThread({ threadId: "thread-1" }),
  searchThreads = [],
}: {
  createdThread?: ReturnType<typeof langGraphThread>;
  fetchedThread?: ReturnType<typeof langGraphThread>;
  searchThreads?: ReturnType<typeof langGraphThread>[];
} = {}) {
  const threads = {
    create: vi.fn(async () => createdThread),
    delete: vi.fn(async () => undefined),
    get: vi.fn(async () => fetchedThread),
    search: vi.fn(async () => searchThreads),
    update: vi.fn(async () => undefined),
  };

  return { threads } satisfies LangGraphThreadListClient;
}

describe("createLangGraphThreadListAdapter", () => {
  it("lists LangGraph threads as assistant-ui thread metadata", async () => {
    const client = createClient({
      searchThreads: [
        langGraphThread({
          threadId: "thread-1",
          metadata: {
            archived: false,
            custom: { last_model: "deepseek:deepseek-v4-pro" },
            title: "RFEM design review",
          },
          stateUpdatedAt: "2026-07-01T10:00:00.000Z",
        }),
        langGraphThread({
          threadId: "thread-2",
          metadata: {
            archived: true,
            custom: { web_search_enabled: true },
            title: "Archived chat",
          },
        }),
      ],
    });
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
      pageSize: 2,
    });

    const result = await adapter.list();

    expect(client.threads.search).toHaveBeenCalledWith({
      limit: 2,
      metadata: { graph_id: "agent" },
      offset: 0,
      select: [
        "thread_id",
        "created_at",
        "updated_at",
        "state_updated_at",
        "metadata",
      ],
      sortBy: "state_updated_at",
      sortOrder: "desc",
    });
    expect(result).toEqual({
      nextCursor: "2",
      threads: [
        {
          custom: { last_model: "deepseek:deepseek-v4-pro" },
          externalId: "thread-1",
          lastMessageAt: new Date("2026-07-01T10:00:00.000Z"),
          remoteId: "thread-1",
          status: "regular",
          title: "RFEM design review",
        },
        {
          custom: { web_search_enabled: true },
          externalId: "thread-2",
          lastMessageAt: new Date("2026-07-01T09:00:00.000Z"),
          remoteId: "thread-2",
          status: "archived",
          title: "Archived chat",
        },
      ],
    });
  });

  it("creates a LangGraph thread and returns its canonical id for remote and external ids", async () => {
    const client = createClient({
      createdThread: langGraphThread({ threadId: "server-thread-id" }),
    });
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
    });

    const result = await adapter.initialize("local-thread-id");

    expect(client.threads.create).toHaveBeenCalledWith({
      graphId: "agent",
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        assistant_id: "agent",
      },
    });
    expect(result).toEqual({
      externalId: "server-thread-id",
      remoteId: "server-thread-id",
    });
  });

  it("adopts the LangGraph thread self-created by the stream runtime", async () => {
    const client = createClient({
      fetchedThread: langGraphThread({
        threadId: "stream-created-thread-id",
        metadata: {
          graph_id: "agent",
          title: "Existing streamed chat",
        },
      }),
    });
    const consumePendingLangGraphThreadId = vi.fn(
      () => "stream-created-thread-id",
    );
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
      consumePendingLangGraphThreadId,
    });

    const result = await adapter.initialize("local-thread-id");

    expect(consumePendingLangGraphThreadId).toHaveBeenCalledOnce();
    expect(client.threads.create).toHaveBeenCalledWith({
      graphId: "agent",
      ifExists: "do_nothing",
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        assistant_id: "agent",
      },
      threadId: "stream-created-thread-id",
    });
    expect(client.threads.get).toHaveBeenCalledWith("stream-created-thread-id");
    expect(client.threads.update).toHaveBeenCalledWith(
      "stream-created-thread-id",
      {
        metadata: {
          [OPENDESIGN_THREAD_METADATA_KEY]: true,
          graph_id: "agent",
          title: "Existing streamed chat",
        },
        returnMinimal: true,
      },
    );
    expect(result).toEqual({
      externalId: "stream-created-thread-id",
      remoteId: "stream-created-thread-id",
    });
  });

  it("fetches one LangGraph thread and maps persisted custom metadata", async () => {
    const client = createClient({
      fetchedThread: langGraphThread({
        threadId: "thread-1",
        metadata: {
          custom: { last_model: "openai:gpt-5.4-mini-2026-03-17" },
          title: "Persisted chat",
        },
      }),
    });
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
    });

    await expect(adapter.fetch("thread-1")).resolves.toMatchObject({
      custom: { last_model: "openai:gpt-5.4-mini-2026-03-17" },
      externalId: "thread-1",
      remoteId: "thread-1",
      status: "regular",
      title: "Persisted chat",
    });
    expect(client.threads.get).toHaveBeenCalledWith("thread-1");
  });

  it("renames, archives, unarchives, and updates custom metadata without replacing unrelated metadata", async () => {
    const client = createClient({
      fetchedThread: langGraphThread({
        threadId: "thread-1",
        metadata: {
          graph_id: "agent",
          owner: "local-user",
          title: "Old title",
        },
      }),
    });
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
    });

    await adapter.rename("thread-1", "New title");
    await adapter.archive("thread-1");
    await adapter.unarchive("thread-1");
    await adapter.updateCustom?.("thread-1", {
      last_model: "deepseek:deepseek-v4-flash",
      web_search_enabled: true,
    });

    expect(client.threads.update).toHaveBeenNthCalledWith(1, "thread-1", {
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        graph_id: "agent",
        owner: "local-user",
        title: "New title",
      },
      returnMinimal: true,
    });
    expect(client.threads.update).toHaveBeenNthCalledWith(2, "thread-1", {
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        archived: true,
        graph_id: "agent",
        owner: "local-user",
        title: "Old title",
      },
      returnMinimal: true,
    });
    expect(client.threads.update).toHaveBeenNthCalledWith(3, "thread-1", {
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        archived: false,
        graph_id: "agent",
        owner: "local-user",
        title: "Old title",
      },
      returnMinimal: true,
    });
    expect(client.threads.update).toHaveBeenNthCalledWith(4, "thread-1", {
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        custom: {
          last_model: "deepseek:deepseek-v4-flash",
          web_search_enabled: true,
        },
        graph_id: "agent",
        owner: "local-user",
        title: "Old title",
      },
      returnMinimal: true,
    });
  });

  it("deletes LangGraph threads through the official threads API", async () => {
    const client = createClient();
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
    });

    await adapter.delete("thread-1");

    expect(client.threads.delete).toHaveBeenCalledWith("thread-1");
  });

  it("generates and persists a simple first-message title without storing messages", async () => {
    const client = createClient({
      fetchedThread: langGraphThread({
        threadId: "thread-1",
        metadata: { graph_id: "agent" },
      }),
    });
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client,
    });

    const stream = await adapter.generateTitle("thread-1", [
      {
        content: [{ type: "text", text: "Please review this RFEM model setup." }],
        role: "user",
      },
    ] as never);
    const chunks = [];
    const reader = stream.getReader();
    for (;;) {
      const item = await reader.read();
      if (item.done) break;
      chunks.push(item.value);
    }

    expect(client.threads.update).toHaveBeenCalledWith("thread-1", {
      metadata: {
        [OPENDESIGN_THREAD_METADATA_KEY]: true,
        graph_id: "agent",
        title: "Please review this RFEM model setup.",
      },
      returnMinimal: true,
    });
    expect(chunks).toContainEqual({
      path: [0],
      part: { type: "text" },
      type: "part-start",
    });
    expect(chunks).toContainEqual({
      path: [0],
      textDelta: "Please review this RFEM model setup.",
      type: "text-delta",
    });
  });
});
