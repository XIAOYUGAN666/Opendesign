import { readFileSync } from "node:fs";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RuntimeProvider } from "@/assistant/RuntimeProvider";

const mocks = vi.hoisted(() => {
  const threadListAdapter = { adapter: "agent-server" };
  const clientThreads = { threads: "client" };

  return {
    useStreamRuntime: vi.fn((_options: unknown) => ({ runtime: "langchain" })),
    Tools: vi.fn((_options: unknown) => ({ tools: "subagent-toolkit" })),
    useAui: vi.fn((_options: unknown) => ({ aui: "configured" })),
    threadListAdapter,
    createAgentServerThreadListAdapter: vi.fn(() => threadListAdapter),
    clientThreads,
    Client: vi.fn(function MockClient() {
      return { threads: clientThreads };
    }),
  };
});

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

vi.mock("@langchain/langgraph-sdk", () => ({
  Client: mocks.Client,
}));

vi.mock("@/assistant/agentServerThreadListAdapter", () => ({
  createAgentServerThreadListAdapter: mocks.createAgentServerThreadListAdapter,
}));

vi.mock("@/assistant/subagents/TaskSubagentToolUI", () => ({ subagentToolkit: { toolkit: "subagents" } }));

vi.mock("@/assistant/approval/ApprovalRuntimeProvider", () => ({
  ApprovalRuntimeProvider: ({ children }: { children: ReactNode }) => (
    <div data-approval-runtime="present">{children}</div>
  ),
}));

vi.mock("@/assistant/ActiveThreadRuntimeLifecycle", () => ({
  ActiveThreadRuntimeLifecycle: () => <div data-active-thread-stream-lifecycle="present" />,
}));

describe("RuntimeProvider", () => {
  beforeEach(() => {
    mocks.useStreamRuntime.mockClear();
    mocks.Tools.mockClear();
    mocks.useAui.mockClear();
  });

  it("uses the official react-langchain default Agent Server connection", () => {
    render(
      <RuntimeProvider>
        <span>child</span>
      </RuntimeProvider>,
    );

    expect(mocks.useStreamRuntime).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
      unstable_threadListAdapter: mocks.threadListAdapter,
    });
    expect(mocks.Tools).toHaveBeenCalledWith({ toolkit: { toolkit: "subagents" } });
    expect(mocks.useAui).toHaveBeenCalledWith({ tools: { tools: "subagent-toolkit" } });
    expect(mocks.useStreamRuntime).toHaveBeenCalledTimes(1);
    expect(document.querySelector("[data-approval-runtime='present']")).toBeInTheDocument();
  });

  it("bounds Agent Server catalog requests so a pending mutation can recover", () => {
    expect(mocks.Client).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:2024",
      timeoutMs: 15_000,
    });
  });

  it("does not add a second remote runtime or a history adapter", () => {
    const source = readFileSync("src/assistant/RuntimeProvider.tsx", "utf8");

    expect(source).not.toContain("useRemoteThreadListRuntime");
    expect(source).not.toContain("ThreadHistoryAdapter");
  });

  it("installs the active thread lifecycle guard inside the runtime provider", () => {
    render(
      <RuntimeProvider>
        <span>child</span>
      </RuntimeProvider>,
    );

    expect(document.querySelector("[data-active-thread-stream-lifecycle='present']")).toBeInTheDocument();
  });
});
