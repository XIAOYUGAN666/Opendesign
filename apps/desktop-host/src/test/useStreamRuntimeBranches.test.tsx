import { act, renderHook, waitFor } from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  type RemoteThreadListAdapter,
  useAui,
} from "@assistant-ui/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

const { mockUseChannel, mockUseStream, streamController } = vi.hoisted(() => ({
  mockUseChannel: vi.fn(() => []),
  mockUseStream: vi.fn(),
  streamController: Symbol("STREAM_CONTROLLER"),
}));

vi.mock("@langchain/react", () => ({
  STREAM_CONTROLLER: streamController,
  useChannel: mockUseChannel,
  useStream: mockUseStream,
}));

import { useStreamRuntime } from "@assistant-ui/react-langchain";

type LangChainMessage = {
  id: string;
  content: string;
  _getType: () => "human" | "ai";
};

type MockStream = {
  messages: LangChainMessage[];
  isLoading: boolean;
  isThreadLoading: boolean;
  values: Record<string, unknown>;
  interrupts: unknown[];
  toolCalls: unknown[];
  subagents: unknown[];
  subgraphs: unknown[];
  error: unknown;
  submit: ReturnType<typeof vi.fn>;
  respond: ReturnType<typeof vi.fn>;
  respondAll: ReturnType<typeof vi.fn>;
  interrupt: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
  client: Record<string, unknown>;
  [streamController]: {
    messageMetadataStore: {
      getSnapshot: ReturnType<typeof vi.fn>;
    };
  };
};

const message = (
  id: string,
  type: "human" | "ai",
  content: string,
): LangChainMessage => ({
  id,
  content,
  _getType: () => type,
});

const createMockStream = (
  messages: LangChainMessage[] = [],
): MockStream => ({
  messages,
  isLoading: false,
  isThreadLoading: false,
  values: {},
  interrupts: [],
  toolCalls: [],
  subagents: [],
  subgraphs: [],
  error: undefined,
  submit: vi.fn(async () => {}),
  respond: vi.fn(),
  respondAll: vi.fn(),
  interrupt: vi.fn(),
  stop: vi.fn(async () => {}),
  client: {},
  [streamController]: {
    messageMetadataStore: {
      getSnapshot: vi.fn(),
    },
  },
});

const createThreadListAdapter = (): RemoteThreadListAdapter => ({
  list: vi.fn(async () => ({ threads: [] })),
  initialize: vi.fn(async () => ({
    externalId: "thread-1",
    remoteId: "thread-1",
  })),
  fetch: vi.fn(async () => ({
    externalId: "thread-1",
    remoteId: "thread-1",
    status: "regular" as const,
  })),
  rename: vi.fn(async () => {}),
  archive: vi.fn(async () => {}),
  unarchive: vi.fn(async () => {}),
  delete: vi.fn(async () => {}),
  generateTitle: vi.fn(async () => new ReadableStream() as never),
});

const renderAui = (
  stream: MockStream,
  threadListAdapter?: RemoteThreadListAdapter,
) => {
  mockUseStream.mockReturnValue(stream);
  const runtimeHook = renderHook(() =>
    useStreamRuntime({
      apiUrl: "/api",
      assistantId: "agent",
      ...(threadListAdapter
        ? { unstable_threadListAdapter: threadListAdapter }
        : {}),
    } as never),
  );
  const Wrapper = ({ children }: { children: ReactNode }) => (
    <AssistantRuntimeProvider runtime={runtimeHook.result.current}>
      {children}
    </AssistantRuntimeProvider>
  );
  Wrapper.displayName = "StreamRuntimeTestWrapper";
  const auiHook = renderHook(() => useAui(), { wrapper: Wrapper });

  return {
    aui: () => auiHook.result.current,
    rerender: () => {
      runtimeHook.rerender();
      auiHook.rerender();
    },
    unmount: () => {
      auiHook.unmount();
      runtimeHook.unmount();
    },
  };
};

const assistantMessages = (aui: ReturnType<typeof useAui>) =>
  aui
    .thread()
    .getState()
    .messages.filter((item) => item.role === "assistant");

const lastAssistant = (aui: ReturnType<typeof useAui>) =>
  assistantMessages(aui).at(-1);

describe("useStreamRuntime branch identity", () => {
  it("recycles the optimistic placeholder when the first real assistant message arrives", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user]);
    stream.isLoading = true;
    const view = renderAui(stream);

    await waitFor(() => {
      const optimistic = lastAssistant(view.aui());
      expect(optimistic?.metadata.isOptimistic).toBe(true);
      expect(optimistic?.branchCount).toBe(1);
      expect(
        view.aui().thread().getState().capabilities.switchBranchDuringRun,
      ).toBe(false);
    });

    stream.messages = [user, message("a1", "ai", "H")];
    view.rerender();

    await waitFor(() => {
      const assistant = lastAssistant(view.aui());
      expect(assistant?.id).toBe("a1");
      expect(assistant?.metadata.isOptimistic).not.toBe(true);
      expect(assistant?.branchCount).toBe(1);
      expect(assistantMessages(view.aui())).toHaveLength(1);
    });
  });

  it("keeps one branch while the same non-optimistic assistant id streams and completes", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([
      user,
      message("a1", "ai", "partial"),
    ]);
    stream.isLoading = true;
    const view = renderAui(stream);

    stream.messages = [user, message("a1", "ai", "complete answer")];
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a1");
      expect(lastAssistant(view.aui())?.branchCount).toBe(1);
    });

    stream.isLoading = false;
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.branchCount).toBe(1);
      expect(assistantMessages(view.aui())).toHaveLength(1);
    });
  });

  it("treats a non-optimistic assistant id change as a real sibling branch", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user, message("a1", "ai", "first")]);
    const view = renderAui(stream);

    stream.messages = [user, message("a2", "ai", "second id")];
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a2");
      expect(lastAssistant(view.aui())?.branchNumber).toBe(2);
      expect(lastAssistant(view.aui())?.branchCount).toBe(2);
    });
  });

  it("reloads through the official fork submit path and preserves both assistant branches", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user, message("a1", "ai", "first")]);
    stream[streamController].messageMetadataStore.getSnapshot.mockReturnValue(
      new Map([["a1", { parentCheckpointId: "cp-u1" }]]),
    );
    const adapter = createThreadListAdapter();
    const view = renderAui(stream, adapter);

    await waitFor(() => {
      expect(view.aui().thread().getState().messages).toHaveLength(2);
    });

    await act(async () => {
      view.aui().thread().message({ index: 1 }).reload();
    });

    await waitFor(() => {
      expect(adapter.initialize).toHaveBeenCalledOnce();
      expect(stream.submit).toHaveBeenCalledWith(null, {
        forkFrom: "cp-u1",
      });
    });

    stream.messages = [user, message("a2", "ai", "regenerated")];
    view.rerender();
    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a2");
      expect(lastAssistant(view.aui())?.branchCount).toBe(2);
    });
  });

  it("edits through the official fork submit path and preserves both user branches", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user, message("a1", "ai", "answer")]);
    const getHistory = vi.fn(async () => [
      {
        checkpoint: { checkpoint_id: "cp-root" },
        values: { messages: [] },
      },
    ]);
    stream.client = { threads: { getHistory } };
    const adapter = createThreadListAdapter();
    const view = renderAui(stream, adapter);

    await waitFor(() => {
      expect(view.aui().thread().getState().messages).toHaveLength(2);
    });

    await act(async () => {
      const composer = view.aui().thread().message({ index: 0 }).composer();
      composer.beginEdit();
      composer.setText("edited question");
      composer.send();
    });

    await waitFor(() => {
      expect(adapter.initialize).toHaveBeenCalledOnce();
      expect(getHistory).toHaveBeenCalledWith("thread-1", { limit: 100 });
      expect(stream.submit).toHaveBeenCalledWith(
        {
          messages: [{ type: "human", content: "edited question" }],
        },
        { forkFrom: "cp-root" },
      );
    });

    stream.messages = [
      message("u2", "human", "edited question"),
      message("a2", "ai", "edited answer"),
    ];
    view.rerender();
    await waitFor(() => {
      const currentUser = view
        .aui()
        .thread()
        .getState()
        .messages.find((item) => item.id === "u2");
      expect(currentUser?.branchCount).toBe(2);
    });
  });

  it("removes an empty optimistic assistant when the run is cancelled", async () => {
    const stream = createMockStream([
      message("u1", "human", "question"),
    ]);
    stream.isLoading = true;
    stream.stop.mockImplementation(async () => {
      stream.isLoading = false;
    });
    const view = renderAui(stream);

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.metadata.isOptimistic).toBe(true);
    });

    act(() => {
      view.aui().thread().cancelRun();
      view.rerender();
    });

    expect(stream.stop).toHaveBeenCalledOnce();
    await waitFor(() => {
      expect(assistantMessages(view.aui())).toHaveLength(0);
    });
  });

  it("keeps one branch when a stable assistant message enters an error state", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([
      user,
      message("a1", "ai", "partial answer"),
    ]);
    stream.isLoading = true;
    const view = renderAui(stream);

    stream.isLoading = false;
    stream.error = new Error("model failed");
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a1");
      expect(lastAssistant(view.aui())?.branchCount).toBe(1);
      expect(assistantMessages(view.aui())).toHaveLength(1);
    });
  });

  it("does not carry repository branches into a fresh runtime instance", async () => {
    const user = message("u1", "human", "question");
    const branchedStream = createMockStream([
      user,
      message("a1", "ai", "first"),
    ]);
    const first = renderAui(branchedStream);

    branchedStream.messages = [user, message("a2", "ai", "second")];
    first.rerender();
    await waitFor(() => {
      expect(lastAssistant(first.aui())?.branchCount).toBe(2);
    });
    first.unmount();

    const second = renderAui(createMockStream());
    await waitFor(() => {
      expect(second.aui().thread().getState().messages).toEqual([]);
    });
  });
});
