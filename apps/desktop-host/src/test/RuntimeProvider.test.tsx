import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeProvider } from "@/assistant/RuntimeProvider";

const mocks = vi.hoisted(() => ({
  createLangGraphThreadListAdapter: vi.fn((_options: unknown) => ({
    adapter: "langgraph-thread-list",
  })),
  useRemoteThreadListRuntime: vi.fn((options: { runtimeHook: () => unknown }) =>
    options.runtimeHook(),
  ),
  useStreamRuntime: vi.fn((_options: unknown) => ({ runtime: "langchain" })),
  Tools: vi.fn((_options: unknown) => ({ tools: "subagent-toolkit" })),
  useAui: vi.fn((_options: unknown) => ({ aui: "configured" })),
}));

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({ aui, children, runtime }: { aui: unknown; children: ReactNode; runtime: unknown }) => (
    <div data-aui={aui ? "present" : "missing"} data-runtime={runtime ? "present" : "missing"}>{children}</div>
  ),
  Tools: (args: unknown) => mocks.Tools(args),
  useRemoteThreadListRuntime: (args: { runtimeHook: () => unknown }) =>
    mocks.useRemoteThreadListRuntime(args),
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
    });
    expect(mocks.useRemoteThreadListRuntime).toHaveBeenCalledWith({
      adapter: { adapter: "langgraph-thread-list" },
      runtimeHook: expect.any(Function),
      threadId: expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i,
      ),
    });
    expect(mocks.useStreamRuntime).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
    });
    expect(mocks.Tools).toHaveBeenCalledWith({ toolkit: { toolkit: "subagents" } });
    expect(mocks.useAui).toHaveBeenCalledWith({ tools: { tools: "subagent-toolkit" } });
    expect(mocks.useStreamRuntime).toHaveBeenCalledTimes(1);
    expect(document.querySelector("[data-approval-runtime='present']")).toBeInTheDocument();
  });

  it("lets the thread list adapter establish the canonical LangGraph thread", () => {
    render(
      <RuntimeProvider>
        <span>child</span>
      </RuntimeProvider>,
    );

    const runtimeOptions = mocks.useStreamRuntime.mock.calls[0]?.[0] as Record<
      string,
      unknown
    >;
    expect(runtimeOptions).not.toHaveProperty("onThreadId", "threadId");
  });
});
