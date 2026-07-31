import { act, renderHook, waitFor } from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  useAui,
} from "@assistant-ui/react";
import { type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
  content: string | Array<Record<string, unknown>>;
  name?: string;
  status?: "error" | "success";
  tool_call_id?: string;
  tool_calls?: Array<{
    args: Record<string, unknown>;
    id: string;
    name: string;
  }>;
  _getType: () => "human" | "ai" | "tool";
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

const renderAui = (stream: MockStream) => {
  mockUseStream.mockReturnValue(stream);
  const runtimeHook = renderHook(() =>
    useStreamRuntime({
      apiUrl: "/api",
      assistantId: "agent",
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

describe("useStreamRuntime message projection and branch state", () => {
  beforeEach(() => {
    mockUseChannel.mockClear();
    mockUseStream.mockReset();
  });

  it("keeps LangChain reasoning, tool calls, and tool results in the rendered thread state", async () => {
    const stream = createMockStream([
      message("u1", "human", "Review the RFEM model"),
      {
        _getType: () => "ai" as const,
        content: [
          { reasoning: "I will inspect the model first.", type: "reasoning" },
          { text: "I am checking the model now.", type: "text" },
        ],
        id: "a1",
        tool_calls: [
          {
            args: { model_id: "M-42" },
            id: "call-1",
            name: "read_model",
          },
        ],
      },
      {
        _getType: () => "tool" as const,
        content: '{"members":12}',
        id: "t1",
        name: "read_model",
        tool_call_id: "call-1",
      },
    ]);
    const view = renderAui(stream);

    await waitFor(() => {
      const assistant = view
        .aui()
        .thread()
        .getState()
        .messages.find((item) => item.id === "a1");

      expect(assistant?.content).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            text: "I will inspect the model first.",
            type: "reasoning",
          }),
          expect.objectContaining({
            text: "I am checking the model now.",
            type: "text",
          }),
          expect.objectContaining({
            args: { model_id: "M-42" },
            toolCallId: "call-1",
            toolName: "read_model",
            type: "tool-call",
          }),
        ]),
      );
    });

    const assistant = view
      .aui()
      .thread()
      .getState()
      .messages.find((item) => item.id === "a1");
    const toolCall = assistant?.content.find(
      (part) => part.type === "tool-call" && part.toolCallId === "call-1",
    );
    expect(toolCall).toEqual(
      expect.objectContaining({ result: '{"members":12}' }),
    );
  });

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
