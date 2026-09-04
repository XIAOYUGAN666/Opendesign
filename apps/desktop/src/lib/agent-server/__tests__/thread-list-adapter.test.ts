import type { ThreadMessage } from "@assistant-ui/react";
import { ReadableStream as NodeReadableStream } from "node:stream/web";

import {
  createRemoteThreadListAdapter,
  createThreadTitle,
} from "@/lib/agent-server/thread-list-adapter";

jest.mock("assistant-stream", () => ({
  createAssistantStream: jest.fn(
    (
      callback: (controller: {
        appendText(text: string): void;
        close(): void;
      }) => void,
    ) => {
      const controller = {
        text: "",
        close() {
          return undefined;
        },
        appendText(this: { text: string }, text: string) {
          if (this !== controller) {
            throw new Error("assistant-stream controller context was lost");
          }
          this.text += text;
        },
      };
      callback(controller);
      return new NodeReadableStream();
    },
  ),
}));

jest.mock("@langchain/langgraph-sdk", () => ({
  Client: jest.fn(),
}));

type FakeThread = {
  thread_id: string;
  created_at: string;
  updated_at: string;
  state_updated_at: string;
  metadata: Record<string, unknown>;
  status: "idle";
  values: Record<string, unknown>;
  interrupts: Record<string, unknown[]>;
};

function makeThread(
  threadId: string,
  updatedAt: string,
  metadata: Record<string, unknown> = { graph_id: "agent" },
): FakeThread {
  return {
    thread_id: threadId,
    created_at: updatedAt,
    updated_at: updatedAt,
    state_updated_at: updatedAt,
    metadata,
    status: "idle",
    values: {},
    interrupts: {},
  };
}

function makeMessage(
  role: ThreadMessage["role"],
  content: readonly Record<string, unknown>[],
): ThreadMessage {
  return {
    id: `${role}-message`,
    role,
    content,
    createdAt: new Date("2026-01-01T00:00:00.000Z"),
    metadata: { custom: {} },
  } as unknown as ThreadMessage;
}

describe("RemoteThreadListAdapter", () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it("filters by graph, requests 21 sorted records, and returns an offset cursor", async () => {
    const matchingThreads = Array.from({ length: 21 }, (_, index) =>
      makeThread(
        `thread-${index}`,
        `2026-01-${String(22 - index).padStart(2, "0")}T00:00:00.000Z`,
        {
          graph_id: "agent",
          opendesign_title: `对话 ${index}`,
        },
      ),
    );
    const threads = [
      ...matchingThreads,
      makeThread("other-graph", "2026-01-01T00:00:00.000Z", {
        graph_id: "other-agent",
      }),
    ];
    const search = jest
      .fn()
      .mockResolvedValueOnce(threads)
      .mockResolvedValueOnce([]);
    const threadApi = {
      create: jest.fn(),
      get: jest.fn(),
      update: jest.fn(),
      delete: jest.fn(),
      search,
    };
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      client: { threads: threadApi } as never,
    });

    const firstPage = await adapter.list();
    const secondPage = await adapter.list({ after: firstPage.nextCursor });

    expect(firstPage.threads).toHaveLength(20);
    expect(
      firstPage.threads.every((thread) => thread.remoteId !== "other-graph"),
    ).toBe(true);
    expect(firstPage.nextCursor).toBe("20");
    expect(secondPage).toEqual({ threads: [] });
    expect(search).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        metadata: { graph_id: "agent" },
        limit: 21,
        offset: 0,
        sortBy: "updated_at",
        sortOrder: "desc",
      }),
    );
    expect(search).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({ offset: 20 }),
    );
  });

  it("initializes one local thread id idempotently and maps thread mutations", async () => {
    const remoteThreadId = "11111111-1111-4111-8111-111111111111";
    const thread = makeThread(remoteThreadId, "2026-01-01T00:00:00.000Z");
    const randomUUID = jest
      .spyOn(globalThis.crypto, "randomUUID")
      .mockReturnValue(remoteThreadId);
    const create = jest.fn().mockResolvedValue(thread);
    const get = jest.fn().mockResolvedValue(thread);
    const update = jest.fn().mockResolvedValue(thread);
    const deleteThread = jest.fn().mockResolvedValue(undefined);
    const threadApi = {
      create,
      get,
      update,
      delete: deleteThread,
      search: jest.fn(),
    };
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      client: { threads: threadApi } as never,
    });

    const first = adapter.initialize("local-thread");
    const second = adapter.initialize("local-thread");

    await expect(Promise.all([first, second])).resolves.toEqual([
      { remoteId: remoteThreadId, externalId: remoteThreadId },
      { remoteId: remoteThreadId, externalId: remoteThreadId },
    ]);
    expect(create).toHaveBeenCalledTimes(1);
    expect(randomUUID).toHaveBeenCalledTimes(1);
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({
        threadId: remoteThreadId,
        graphId: "agent",
        ifExists: "do_nothing",
        metadata: expect.objectContaining({
          graph_id: "agent",
          opendesign_title: "新对话…",
          opendesign_archived: false,
        }),
      }),
    );

    await expect(adapter.fetch(remoteThreadId)).resolves.toMatchObject({
      remoteId: remoteThreadId,
      title: "新对话…",
    });
    await adapter.rename(remoteThreadId, "新的标题");
    await adapter.archive(remoteThreadId);
    await adapter.unarchive(remoteThreadId);
    await adapter.delete(remoteThreadId);

    expect(get).toHaveBeenCalledWith(remoteThreadId);
    expect(update).toHaveBeenNthCalledWith(1, remoteThreadId, {
      metadata: { opendesign_title: "新的标题" },
    });
    expect(update).toHaveBeenNthCalledWith(2, remoteThreadId, {
      metadata: { opendesign_archived: true },
    });
    expect(update).toHaveBeenNthCalledWith(3, remoteThreadId, {
      metadata: { opendesign_archived: false },
    });
    expect(deleteThread).toHaveBeenCalledWith(remoteThreadId);
  });

  it("reuses the remote id after a failed initialization", async () => {
    const remoteThreadId = "22222222-2222-4222-8222-222222222222";
    const thread = makeThread(remoteThreadId, "2026-01-01T00:00:00.000Z");
    const randomUUID = jest
      .spyOn(globalThis.crypto, "randomUUID")
      .mockReturnValue(remoteThreadId);
    const create = jest
      .fn()
      .mockRejectedValueOnce(new Error("temporary failure"))
      .mockResolvedValueOnce(thread);
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      client: {
        threads: {
          create,
          get: jest.fn(),
          update: jest.fn(),
          delete: jest.fn(),
          search: jest.fn(),
        },
      } as never,
    });

    await expect(adapter.initialize("local-thread")).rejects.toThrow(
      "temporary failure",
    );
    await expect(adapter.initialize("local-thread")).resolves.toEqual({
      remoteId: remoteThreadId,
      externalId: remoteThreadId,
    });

    expect(randomUUID).toHaveBeenCalledTimes(1);
    expect(create).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({ threadId: remoteThreadId }),
    );
    expect(create).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({ threadId: remoteThreadId }),
    );
  });

  it("creates an assistant stream after persisting the first-message title", async () => {
    const update = jest.fn().mockResolvedValue(undefined);
    const threadApi = {
      create: jest.fn(),
      get: jest.fn(),
      update,
      delete: jest.fn(),
      search: jest.fn(),
    };
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      client: { threads: threadApi } as never,
    });

    const stream = await adapter.generateTitle("thread-1", [
      makeMessage("user", [{ type: "text", text: "你好   世界" }]),
    ]);

    expect(stream).toBeInstanceOf(NodeReadableStream);
    expect(update).toHaveBeenCalledWith("thread-1", {
      metadata: { opendesign_title: "你好 世界…" },
    });
  });
});

describe("createThreadTitle", () => {
  it("normalizes whitespace and counts graphemes without splitting emoji", () => {
    const title = createThreadTitle([
      makeMessage("assistant", [{ type: "text", text: "不要使用这一条" }]),
      makeMessage("user", [
        { type: "text", text: "  一二三四五六七八👩‍💻ABC   " },
      ]),
    ]);

    expect(title).toBe("一二三四五六七八👩‍💻ABC…");
  });

  it("uses the fallback for empty, non-text, and missing user messages", () => {
    expect(createThreadTitle([])).toBe("新对话…");
    expect(
      createThreadTitle([
        makeMessage("user", [
          { type: "image", image: "data:image/png;base64," },
        ]),
      ]),
    ).toBe("新对话…");
  });

  it("always appends one ellipsis, including an exactly twelve-grapheme title", () => {
    expect(
      createThreadTitle([
        makeMessage("user", [{ type: "text", text: "abcdefghijklmnop" }]),
      ]),
    ).toBe("abcdefghijkl…");
  });
});
