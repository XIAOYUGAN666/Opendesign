import { AssistantRuntimeProvider, useLocalRuntime } from "@assistant-ui/react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { AnyStream, SubagentDiscoverySnapshot } from "@langchain/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SubagentTranscript } from "@/assistant/subagents/SubagentTranscript";

class TestResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

Object.assign(globalThis, { ResizeObserver: TestResizeObserver });
Object.assign(HTMLElement.prototype, { scrollTo() {} });

const mocks = vi.hoisted(() => ({
  messages: [] as object[],
  toolCalls: [] as object[],
  useMessages: vi.fn(),
  useToolCalls: vi.fn(),
}));

vi.mock("@langchain/react", async () => {
  const actual = await vi.importActual<typeof import("@langchain/react")>("@langchain/react");
  return {
    ...actual,
    useMessages: (stream: unknown, subagent: unknown) => {
      mocks.useMessages(stream, subagent);
      return mocks.messages;
    },
    useToolCalls: (stream: unknown, subagent: unknown) => {
      mocks.useToolCalls(stream, subagent);
      return mocks.toolCalls;
    },
  };
});

const stream = { threadId: "thread-1" } as unknown as AnyStream;
const subagent = {
  id: "call-task",
  name: "knowledge-graph-researcher",
  namespace: ["tools:execution"],
  parentId: null,
  depth: 0,
  status: "complete",
  taskInput: "Research timber constraints",
  output: "summary",
  startedAt: new Date("2026-07-11T00:00:00Z"),
  completedAt: new Date("2026-07-11T00:00:02Z"),
} as SubagentDiscoverySnapshot;

const ai = (content: string, tool_calls: object[] = []) => ({
  _getType: () => "ai",
  content,
  id: `ai-${content || "tool"}`,
  tool_calls,
});

const human = (content: string) => ({
  _getType: () => "human",
  content,
  id: "human-1",
});

const tool = (
  content: string,
  status: "success" | "error" = "success",
  name = "query_knowledge_graph",
  toolCallId = "call-cypher",
) => ({
  _getType: () => "tool",
  content,
  id: "tool-1",
  name,
  tool_call_id: toolCallId,
  status,
});

function Wrapper({ children }: { children: ReactNode }) {
  const runtime = useLocalRuntime({ run: async function* () {} });
  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}

describe("SubagentTranscript", () => {
  beforeEach(() => {
    mocks.messages = [];
    mocks.toolCalls = [];
    mocks.useMessages.mockClear();
    mocks.useToolCalls.mockClear();
  });

  it("renders the scoped readonly trace and preserves Cypher evidence", async () => {
    const user = userEvent.setup();
    mocks.messages = [
      human("Research timber constraints"),
      ai("", [{ id: "call-cypher", name: "query_knowledge_graph", args: { question: "MATCH (n) RETURN n LIMIT 5" } }]),
      tool(JSON.stringify({
        status: "ok",
        operation: "query",
        fingerprint: "schema-1",
        data: {
          cypher: "MATCH (n:Clause) RETURN count(n) AS total LIMIT 1",
          documents: [{ content: '{"total":12}', metadata: { strategy: "text2cypher" } }],
        },
        error: null,
        truncated: false,
        counts: { total: 1, returned: 1, omitted: 0 },
      })),
      ai("Use GL24h for the member."),
    ];
    mocks.toolCalls = [{ id: "call-cypher" }];

    render(<SubagentTranscript stream={stream} subagent={subagent} />, { wrapper: Wrapper });

    expect(mocks.useMessages).toHaveBeenCalledWith(stream, subagent);
    expect(mocks.useToolCalls).toHaveBeenCalledWith(stream, subagent);
    expect(screen.queryByText(/MATCH \(n\) RETURN n LIMIT 5/)).not.toBeInTheDocument();

    await user.click(screen.getByText(/query_knowledge_graph/));

    expect(screen.getByText(/MATCH \(n\) RETURN n LIMIT 5/)).toBeInTheDocument();
    expect(screen.getByText(/MATCH \(n:Clause\) RETURN count\(n\) AS total LIMIT 1/)).toBeInTheDocument();
    expect(screen.getByText(/text2cypher/)).toBeInTheDocument();
    expect(screen.getAllByText(/total/).length).toBeGreaterThan(0);
  });

  it("keeps a failed tool inspectable", () => {
    mocks.messages = [
      ai("", [{ id: "call-cypher", name: "inspect_knowledge_graph", args: { refresh: true } }]),
      tool(JSON.stringify({
        status: "unavailable",
        operation: "inspect",
        fingerprint: null,
        data: null,
        error: { code: "neo4j_configuration_missing", message: "Knowledge graph is not configured.", retryable: false },
        truncated: false,
        counts: { missing: 4 },
      }), "error", "inspect_knowledge_graph"),
    ];

    render(
      <SubagentTranscript
        stream={stream}
        subagent={{ ...subagent, status: "error", error: "Knowledge graph is not configured." }}
      />,
      { wrapper: Wrapper },
    );

    expect(screen.getByText(/refresh/)).toBeInTheDocument();
    expect(screen.getByText(/neo4j_configuration_missing/)).toBeInTheDocument();
  });

  it("does not crash when a streamed tool result temporarily has no matching call", () => {
    mocks.messages = [
      ai("Listing graph files", [{ id: "call-ls", name: "ls", args: { path: "/skills" } }]),
      tool("late result from another tool delta", "success", "query_knowledge_graph", "call_00_GIeqoILbbVkWSXhhVyAW5118"),
    ];

    render(<SubagentTranscript stream={stream} subagent={{ ...subagent, status: "running" }} />, { wrapper: Wrapper });

    expect(screen.getByText("Listing graph files")).toBeInTheDocument();
    expect(screen.getByText(/"path": "\/skills"/)).toBeInTheDocument();
    expect(screen.queryByText("late result from another tool delta")).not.toBeInTheDocument();
  });
});
