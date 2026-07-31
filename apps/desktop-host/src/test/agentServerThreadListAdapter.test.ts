import { describe, expect, it, vi } from "vitest";
import { createAgentServerThreadListAdapter } from "@/assistant/agentServerThreadListAdapter";

type ServerThread = {
  thread_id: string;
  metadata: Record<string, unknown>;
  state_updated_at?: string;
  updated_at: string;
};

function makeServerThread(overrides: Partial<ServerThread> = {}): ServerThread {
  return {
    thread_id: "thread-default",
    metadata: { graph_id: "agent" },
    updated_at: "2026-07-31T07:00:00Z",
    ...overrides,
  };
}

function makeThreadsClient({
  searchResult = [],
  getResult = makeServerThread(),
  createResult = makeServerThread({ thread_id: "thread-created" }),
}: {
  searchResult?: ServerThread[];
  getResult?: ServerThread;
  createResult?: ServerThread;
} = {}) {
  return {
    search: vi.fn().mockResolvedValue(searchResult),
    get: vi.fn().mockResolvedValue(getResult),
    create: vi.fn().mockResolvedValue(createResult),
    update: vi.fn(),
    delete: vi.fn(),
  };
}

describe("Agent Server thread list adapter", () => {
  it("lists Agent Server threads using an opaque page-size-plus-one cursor", async () => {
    const firstPage = Array.from({ length: 21 }, (_, index) =>
      makeServerThread({
        thread_id: `thread-${index + 1}`,
        state_updated_at: "2026-07-31T08:00:00Z",
        metadata: {
          graph_id: "agent",
          opendesign_title: index === 0 ? "现有任务" : undefined,
          opendesign_custom: index === 0 ? { is_unread: true } : undefined,
          opendesign_archived: index === 1,
        },
      }),
    );
    const threads = makeThreadsClient({ searchResult: firstPage });
    const adapter = createAgentServerThreadListAdapter(threads as never, {
      graphId: "agent",
      pageSize: 20,
    });

    const result = await adapter.list();

    expect(result.threads).toHaveLength(20);
    expect(result.threads.slice(0, 2)).toMatchObject([
      {
        remoteId: "thread-1",
        externalId: "thread-1",
        status: "regular",
        title: "现有任务",
        custom: { is_unread: true },
        lastMessageAt: new Date("2026-07-31T08:00:00Z"),
      },
      {
        remoteId: "thread-2",
        status: "archived",
      },
    ]);
    expect(result.nextCursor).toBe("offset:20");
    expect(threads.search).toHaveBeenCalledWith({
      limit: 21,
      metadata: { graph_id: "agent" },
      offset: 0,
      sortBy: "updated_at",
      sortOrder: "desc",
    });

    await adapter.list({ after: "offset:20" });
    expect(threads.search).toHaveBeenLastCalledWith({
      limit: 21,
      metadata: { graph_id: "agent" },
      offset: 20,
      sortBy: "updated_at",
      sortOrder: "desc",
    });
  });

  it("maps legacy metadata safely and falls back to updated_at", async () => {
    const threads = makeThreadsClient({
      searchResult: [
        makeServerThread({
          thread_id: "legacy-thread",
          metadata: { graph_id: "agent" },
          updated_at: "2026-07-31T07:00:00Z",
        }),
      ],
    });
    const adapter = createAgentServerThreadListAdapter(threads as never, {
      graphId: "agent",
    });

    await expect(adapter.list()).resolves.toEqual({
      threads: [
        {
          remoteId: "legacy-thread",
          externalId: "legacy-thread",
          status: "regular",
          title: undefined,
          custom: undefined,
          lastMessageAt: new Date("2026-07-31T07:00:00Z"),
        },
      ],
    });
  });

  it("creates a real Agent Server thread during initialize", async () => {
    const threads = makeThreadsClient({
      createResult: makeServerThread({ thread_id: "thread-created" }),
    });
    const adapter = createAgentServerThreadListAdapter(threads as never, {
      graphId: "agent",
    });

    await expect(adapter.initialize("__LOCALID_1")).resolves.toEqual({
      remoteId: "thread-created",
      externalId: "thread-created",
    });
    expect(threads.create).toHaveBeenCalledWith({
      graphId: "agent",
      metadata: { opendesign_archived: false },
    });
  });

  it("fetches by remote ID without an implicit create fallback", async () => {
    const threads = makeThreadsClient({
      getResult: makeServerThread({ thread_id: "thread-existing" }),
    });
    const adapter = createAgentServerThreadListAdapter(threads as never, {
      graphId: "agent",
    });

    await expect(adapter.fetch("thread-existing")).resolves.toMatchObject({
      remoteId: "thread-existing",
      externalId: "thread-existing",
    });
    expect(threads.get).toHaveBeenCalledWith("thread-existing");
    expect(threads.create).not.toHaveBeenCalled();
  });

  it("rejects a malformed opaque cursor before searching", async () => {
    const threads = makeThreadsClient();
    const adapter = createAgentServerThreadListAdapter(threads as never, {
      graphId: "agent",
    });

    await expect(adapter.list({ after: "page-2" })).rejects.toThrow(
      "Invalid Agent Server thread cursor",
    );
    expect(threads.search).not.toHaveBeenCalled();
  });
});
