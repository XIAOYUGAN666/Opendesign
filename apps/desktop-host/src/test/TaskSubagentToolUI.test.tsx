import { AssistantRuntimeProvider, useLocalRuntime } from "@assistant-ui/react";
import { render, screen } from "@testing-library/react";
import type { SubagentDiscoverySnapshot } from "@assistant-ui/react-langchain";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TaskSubagentToolUI } from "@/assistant/subagents/TaskSubagentToolUI";

const snapshot: SubagentDiscoverySnapshot = { id: "call-task", name: "knowledge-graph-researcher", namespace: ["tools:call-task"], parentId: null, depth: 0, status: "running", taskInput: "Research timber", startedAt: new Date(), completedAt: null };
const mocks = vi.hoisted(() => ({ subagents: new Map<string, SubagentDiscoverySnapshot>(), stream: { threadId: "thread-1" } }));
vi.mock("@assistant-ui/react-langchain", async () => { const actual = await vi.importActual<typeof import("@assistant-ui/react-langchain")>("@assistant-ui/react-langchain"); return { ...actual, useLangChainSubagents: () => mocks.subagents, useLangChainStream: () => mocks.stream }; });
vi.mock("@/assistant/subagents/SubagentTranscript", () => ({ SubagentTranscript: ({ subagent }: { subagent: SubagentDiscoverySnapshot }) => <div>{subagent.name} transcript</div> }));
function Wrapper({ children }: { children: ReactNode }) {
  const runtime = useLocalRuntime({ run: async function* () {} });
  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
describe("TaskSubagentToolUI", () => {
  beforeEach(() => {
    mocks.subagents = new Map();
  });

  it("matches a snapshot by task tool-call id", () => {
    mocks.subagents = new Map([["knowledge", snapshot]]);
    render(<TaskSubagentToolUI type="tool-call" toolCallId="call-task" toolName="task" args={{ description: "fallback" }} argsText='{}' status={{ type: "running" }} addResult={vi.fn()} resume={vi.fn()} respondToApproval={vi.fn()} />);
    expect(screen.getByText("knowledge-graph-researcher transcript")).toBeInTheDocument();
  });

  it("renders only the snapshot whose id equals the parent task call", () => {
    mocks.subagents = new Map([
      ["first", { ...snapshot, id: "call-first", name: "first-researcher" }],
      ["second", { ...snapshot, id: "call-second", name: "second-researcher" }],
    ]);

    render(<TaskSubagentToolUI type="tool-call" toolCallId="call-second" toolName="task" args={{ description: "Research second" }} argsText='{}' status={{ type: "running" }} addResult={vi.fn()} resume={vi.fn()} respondToApproval={vi.fn()} />);

    expect(screen.getByText("second-researcher transcript")).toBeInTheDocument();
    expect(screen.queryByText("first-researcher transcript")).not.toBeInTheDocument();
  });

  it("falls back when the parent task has no matching snapshot", () => {
    render(<TaskSubagentToolUI type="tool-call" toolCallId="unmatched" toolName="task" args={{ description: "fallback" }} argsText='{}' status={{ type: "running" }} addResult={vi.fn()} resume={vi.fn()} respondToApproval={vi.fn()} />, { wrapper: Wrapper });

    expect(screen.getByRole("button", { name: /task/i })).toBeInTheDocument();
  });
});
