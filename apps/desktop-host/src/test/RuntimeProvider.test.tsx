import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeProvider } from "@/assistant/RuntimeProvider";

const mocks = vi.hoisted(() => ({
  createLangGraphThreadListAdapter: vi.fn((_options: unknown) => ({
    adapter: "langgraph-thread-list",
  })),
  useStreamRuntime: vi.fn((_options: unknown) => ({ runtime: "langchain" })),
}));

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({ children, runtime }: { children: ReactNode; runtime: unknown }) => (
    <div data-runtime={runtime ? "present" : "missing"}>{children}</div>
  ),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (args: unknown) => mocks.useStreamRuntime(args),
}));

vi.mock("@/assistant/langGraphThreadListAdapter", () => ({
  createLangGraphThreadListAdapter: (args: unknown) =>
    mocks.createLangGraphThreadListAdapter(args),
}));

describe("RuntimeProvider", () => {
  it("uses assistant-ui LangChain runtime with LangGraph thread persistence", () => {
    render(
      <RuntimeProvider>
        <span>child</span>
      </RuntimeProvider>,
    );

    expect(mocks.createLangGraphThreadListAdapter).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
      consumePendingLangGraphThreadId: expect.any(Function),
    });
    expect(mocks.useStreamRuntime).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
      onThreadId: expect.any(Function),
      unstable_threadListAdapter: { adapter: "langgraph-thread-list" },
    });
  });

  it("passes stream-created LangGraph thread ids to the thread list adapter", () => {
    render(
      <RuntimeProvider>
        <span>child</span>
      </RuntimeProvider>,
    );

    const runtimeOptions = mocks.useStreamRuntime.mock.calls[0]?.[0] as {
      onThreadId?: (threadId: string) => void;
    };
    const adapterOptions = mocks.createLangGraphThreadListAdapter.mock.calls[0]?.[0] as {
      consumePendingLangGraphThreadId?: () => string | undefined;
    };

    runtimeOptions.onThreadId?.("stream-created-thread-id");

    expect(adapterOptions.consumePendingLangGraphThreadId?.()).toBe(
      "stream-created-thread-id",
    );
    expect(adapterOptions.consumePendingLangGraphThreadId?.()).toBeUndefined();
  });
});
