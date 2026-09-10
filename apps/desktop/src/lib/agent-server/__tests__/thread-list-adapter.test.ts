import type { ThreadMessage } from "@assistant-ui/react";
import { Client as LangGraphClient } from "@langchain/langgraph-sdk";
import { ReadableStream as NodeReadableStream } from "node:stream/web";

import {
  createRemoteThreadListAdapter,
  createThreadTitle,
} from "@/lib/agent-server/thread-list-adapter";
import type { ProjectSelectionPort } from "@/lib/projects/project-selection-store";

const streamEvents: string[] = [];
const TEST_PROJECT_ID = "11111111-1111-4111-8111-111111111111";
const TEST_BINDING = {
  projectId: TEST_PROJECT_ID,
  workspaceBindingVersion: 1,
};

function makeSelection(
  value: typeof TEST_BINDING | null = TEST_BINDING,
): ProjectSelectionPort {
  return {
    getForInitialize: jest.fn().mockReturnValue(value),
    bindRemote: jest.fn(),
    reset: jest.fn(),
    subscribe: jest.fn().mockReturnValue(() => undefined),
  };
}

jest.mock("assistant-stream", () => ({
  createAssistantStream: jest.fn(
    (
      callback: (controller: {
        appendText(text: string): void;
        close(): void;
      }) => void | Promise<void>,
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
          streamEvents.push("append");
          this.text += text;
        },
      };
      void callback(controller);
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
    streamEvents.length = 0;
  });

  it("filters by graph, requests 21 sorted records, and returns an offset cursor", async () => {
    const matchingThreads = Array.from({ length: 21 }, (_, index) =>
      makeThread(
        `thread-${index}`,
        `2026-01-${String(22 - index).padStart(2, "0")}T00:00:00.000Z`,
        {
          graph_id: "agent",
          title: `对话 ${index}`,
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
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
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

  it("maps metadata.title and ignores retired title fields and placeholders", async () => {
    const threadApi = {
      create: jest.fn(),
      get: jest.fn(),
      update: jest.fn(),
      delete: jest.fn(),
      search: jest.fn().mockResolvedValue([
        makeThread("official-title", "2026-01-03T00:00:00.000Z", {
          graph_id: "agent",
          title: "结构设计审查",
          opendesign_title: "不应读取",
        }),
        makeThread("retired-only", "2026-01-02T00:00:00.000Z", {
          graph_id: "agent",
          opendesign_title: "不应显示",
        }),
        makeThread("blank", "2026-01-01T00:00:00.000Z", {
          graph_id: "agent",
          title: "   ",
        }),
        makeThread("placeholder", "2025-12-31T00:00:00.000Z", {
          graph_id: "agent",
          title: "新对话…",
          archived: true,
        }),
        makeThread("spaced-placeholder", "2025-12-30T00:00:00.000Z", {
          graph_id: "agent",
          title: " 新对话… ",
        }),
      ]),
    };
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
      client: { threads: threadApi } as never,
    });

    await expect(adapter.list()).resolves.toEqual({
      threads: [
        expect.objectContaining({
          remoteId: "official-title",
          status: "regular",
          title: "结构设计审查",
        }),
        expect.objectContaining({
          remoteId: "retired-only",
          status: "regular",
          title: undefined,
        }),
        expect.objectContaining({
          remoteId: "blank",
          status: "regular",
          title: undefined,
        }),
        expect.objectContaining({
          remoteId: "placeholder",
          status: "archived",
          title: undefined,
        }),
        expect.objectContaining({
          remoteId: "spaced-placeholder",
          status: "regular",
          title: undefined,
        }),
      ],
    });
  });

  it("maps bound, migration-pending, and explicitly pending metadata to custom fields", async () => {
    const threadApi = {
      create: jest.fn(),
      get: jest.fn(),
      update: jest.fn(),
      delete: jest.fn(),
      search: jest.fn().mockResolvedValue([
        makeThread("bound", "2026-01-03T00:00:00.000Z", {
          graph_id: "agent",
          project_id: TEST_PROJECT_ID,
          workspace_binding_version: 3,
        }),
        makeThread("legacy", "2026-01-02T00:00:00.000Z"),
        makeThread("pending", "2026-01-01T00:00:00.000Z", {
          graph_id: "agent",
          project_id: TEST_PROJECT_ID,
          workspace_binding_version: 3,
          migration_state: "pending",
        }),
      ]),
    };
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
      client: { threads: threadApi } as never,
    });

    await expect(adapter.list()).resolves.toMatchObject({
      threads: [
        {
          remoteId: "bound",
          custom: {
            projectId: TEST_PROJECT_ID,
            workspaceBindingVersion: 3,
          },
        },
        {
          remoteId: "legacy",
          custom: { migrationState: "pending" },
        },
        {
          remoteId: "pending",
          custom: {
            projectId: TEST_PROJECT_ID,
            workspaceBindingVersion: 3,
            migrationState: "pending",
          },
        },
      ],
    });
  });

  it("rejects initialization without a draft Project before calling LangGraph", async () => {
    const create = jest.fn();
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(null),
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

    await expect(adapter.initialize("local-thread")).rejects.toMatchObject({
      category: "PROJECT_REQUIRED",
    });
    expect(create).not.toHaveBeenCalled();
  });

  it("revalidates an ifExists collision and rejects a mismatched existing Project", async () => {
    const remoteThreadId = "33333333-3333-4333-8333-333333333333";
    const wrongThread = makeThread(remoteThreadId, "2026-01-01T00:00:00.000Z", {
      graph_id: "agent",
      project_id: "44444444-4444-4444-8444-444444444444",
      workspace_binding_version: 1,
    });
    const create = jest.fn().mockResolvedValue(wrongThread);
    const get = jest.fn().mockResolvedValue(wrongThread);
    const selection = makeSelection();
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection,
      client: {
        threads: {
          create,
          get,
          update: jest.fn(),
          delete: jest.fn(),
          search: jest.fn(),
        },
      } as never,
    });

    await expect(adapter.initialize("local-thread")).rejects.toMatchObject({
      category: "THREAD_PROJECT_MISMATCH",
    });
    expect(get).toHaveBeenCalledWith(remoteThreadId);
    expect(selection.bindRemote).not.toHaveBeenCalled();
  });

  it("creates the default SDK client with the Agent UI bearer", async () => {
    const search = jest.fn().mockResolvedValue([]);
    jest.mocked(LangGraphClient).mockImplementationOnce(
      (
        options: {
          apiUrl?: string;
          defaultHeaders?: Record<string, string | null | undefined>;
        } = {},
      ) =>
        ({
          threads: {
            create: jest.fn(),
            get: jest.fn(),
            update: jest.fn(),
            delete: jest.fn(),
            search,
          },
          options,
        }) as never,
    );

    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
    });

    await adapter.list();

    expect(LangGraphClient).toHaveBeenLastCalledWith({
      apiUrl: "http://127.0.0.1:8123",
      defaultHeaders: { Authorization: "Bearer test-ui-access-token" },
    });
    expect(search).toHaveBeenCalledTimes(1);
  });

  it("initializes one local thread id idempotently and maps thread mutations", async () => {
    const remoteThreadId = "11111111-1111-4111-8111-111111111111";
    const thread = makeThread(remoteThreadId, "2026-01-01T00:00:00.000Z", {
      graph_id: "agent",
      project_id: TEST_PROJECT_ID,
      workspace_binding_version: 1,
    });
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
    const selection = makeSelection();
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection,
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
        metadata: {
          graph_id: "agent",
          project_id: TEST_PROJECT_ID,
          workspace_binding_version: 1,
          archived: false,
        },
      }),
    );
    expect(selection.bindRemote).toHaveBeenCalledWith(
      "local-thread",
      remoteThreadId,
      TEST_BINDING,
    );

    await expect(adapter.fetch(remoteThreadId)).resolves.toMatchObject({
      remoteId: remoteThreadId,
      title: undefined,
    });
    await adapter.rename(remoteThreadId, "新的标题");
    await adapter.archive(remoteThreadId);
    await adapter.unarchive(remoteThreadId);
    await adapter.delete(remoteThreadId);

    expect(get).toHaveBeenCalledWith(remoteThreadId);
    expect(update).toHaveBeenNthCalledWith(1, remoteThreadId, {
      metadata: { title: "新的标题" },
    });
    expect(update).toHaveBeenNthCalledWith(2, remoteThreadId, {
      metadata: { archived: true },
    });
    expect(update).toHaveBeenNthCalledWith(3, remoteThreadId, {
      metadata: { archived: false },
    });
    expect(deleteThread).toHaveBeenCalledWith(remoteThreadId);
  });

  it("reuses the remote id after a failed initialization", async () => {
    const remoteThreadId = "22222222-2222-4222-8222-222222222222";
    const thread = makeThread(remoteThreadId, "2026-01-01T00:00:00.000Z", {
      graph_id: "agent",
      project_id: TEST_PROJECT_ID,
      workspace_binding_version: 1,
    });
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
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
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
    const update = jest.fn().mockImplementation(async () => {
      streamEvents.push("update");
    });
    const threadApi = {
      create: jest.fn(),
      get: jest
        .fn()
        .mockResolvedValue(makeThread("thread-1", "2026-01-01T00:00:00.000Z")),
      update,
      delete: jest.fn(),
      search: jest.fn(),
    };
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
      client: { threads: threadApi } as never,
    });

    const stream = await adapter.generateTitle("thread-1", [
      makeMessage("user", [{ type: "text", text: "你好   世界" }]),
    ]);
    await new Promise<void>((resolve) => window.setTimeout(resolve, 0));

    expect(stream).toBeInstanceOf(NodeReadableStream);
    expect(update).toHaveBeenCalledWith("thread-1", {
      metadata: { title: "你好 世界…" },
    });
    expect(streamEvents).toEqual(["update", "append"]);
  });

  it("does not save a title for an empty thread", async () => {
    const update = jest.fn();
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
      client: {
        threads: {
          create: jest.fn(),
          get: jest
            .fn()
            .mockResolvedValue(
              makeThread("thread-1", "2026-01-01T00:00:00.000Z"),
            ),
          update,
          delete: jest.fn(),
          search: jest.fn(),
        },
      } as never,
    });

    await adapter.generateTitle("thread-1", []);
    await Promise.resolve();

    expect(update).not.toHaveBeenCalled();
    expect(streamEvents).toEqual([]);
  });

  it("does not overwrite an existing metadata.title", async () => {
    const update = jest.fn();
    const get = jest.fn().mockResolvedValue(
      makeThread("thread-1", "2026-01-01T00:00:00.000Z", {
        graph_id: "agent",
        title: "保留的标题",
      }),
    );
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
      client: {
        threads: {
          create: jest.fn(),
          get,
          update,
          delete: jest.fn(),
          search: jest.fn(),
        },
      } as never,
    });

    await adapter.generateTitle("thread-1", [
      makeMessage("user", [{ type: "text", text: "新的内容" }]),
    ]);
    await Promise.resolve();

    expect(get).toHaveBeenCalledWith("thread-1");
    expect(update).not.toHaveBeenCalled();
    expect(streamEvents).toEqual([]);
  });

  it("coalesces concurrent title requests for the same remote thread", async () => {
    const update = jest.fn().mockImplementation(async () => {
      streamEvents.push("update");
    });
    const get = jest
      .fn()
      .mockResolvedValue(makeThread("thread-1", "2026-01-01T00:00:00.000Z"));
    const adapter = createRemoteThreadListAdapter({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken: "test-ui-access-token",
      selection: makeSelection(),
      client: {
        threads: {
          create: jest.fn(),
          get,
          update,
          delete: jest.fn(),
          search: jest.fn(),
        },
      } as never,
    });

    await Promise.all([
      adapter.generateTitle("thread-1", [
        makeMessage("user", [{ type: "text", text: "第一个标题" }]),
      ]),
      adapter.generateTitle("thread-1", [
        makeMessage("user", [{ type: "text", text: "第二个标题" }]),
      ]),
    ]);
    await new Promise<void>((resolve) => window.setTimeout(resolve, 0));

    expect(update).toHaveBeenCalledTimes(1);
    expect(update).toHaveBeenCalledWith("thread-1", {
      metadata: { title: "第一个标题…" },
    });
    expect(streamEvents).toEqual(["update", "append", "append"]);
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

  it("returns no title for empty, non-text, and missing user messages", () => {
    expect(createThreadTitle([])).toBeUndefined();
    expect(
      createThreadTitle([
        makeMessage("user", [
          { type: "image", image: "data:image/png;base64," },
        ]),
      ]),
    ).toBeUndefined();
  });

  it("always appends one ellipsis, including an exactly twelve-grapheme title", () => {
    expect(
      createThreadTitle([
        makeMessage("user", [{ type: "text", text: "abcdefghijklmnop" }]),
      ]),
    ).toBe("abcdefghijkl…");
  });
});
