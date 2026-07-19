import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeProvider } from "@/assistant/RuntimeProvider";

const mocks = vi.hoisted(() => ({
  createLangGraphThreadListAdapter: vi.fn((_options: unknown) => ({
    adapter: "langgraph-thread-list",
  })),
  useStreamRuntime: vi.fn((_options: unknown) => ({ runtime: "langchain" })),
  Tools: vi.fn((_options: unknown) => ({ tools: "subagent-toolkit" })),
  useAui: vi.fn((_options: unknown) => ({ aui: "configured" })),
}));

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({ aui, children, runtime }: { aui: unknown; children: ReactNode; runtime: unknown }) => (
    <div data-aui={aui ? "present" : "missing"} data-runtime={runtime ? "present" : "missing"}>{children}</div>
  ),
  Tools: (args: unknown) => mocks.Tools(args),
  useAui: (args: unknown) => mocks.useAui(args),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (args: unknown) => mocks.useStreamRuntime(args),
}));

vi.mock("@/assistant/langGraphThreadListAdapter", () => ({
  createLangGraphThreadListAdapter: (args: unknown) =>
    mocks.createLangGraphThreadListAdapter(args),
}));

vi.mock("@/assistant/subagents/TaskSubagentToolUI", () => ({ subagentToolkit: { toolkit: "subagents" } }));

vi.mock("@/assistant/approval/ApprovalRuntimeProvider", () => ({
  ApprovalRuntimeProvider: ({ children }: { children: ReactNode }) => (
    <div data-approval-runtime="present">{children}</div>
  ),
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
    expect(mocks.Tools).toHaveBeenCalledWith({ toolkit: { toolkit: "subagents" } });
    expect(mocks.useAui).toHaveBeenCalledWith({ tools: { tools: "subagent-toolkit" } });
    expect(mocks.useStreamRuntime).toHaveBeenCalledTimes(1);
    expect(document.querySelector("[data-approval-runtime='present']")).toBeInTheDocument();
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
