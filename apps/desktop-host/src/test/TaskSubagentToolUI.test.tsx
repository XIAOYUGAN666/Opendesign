import { render, screen } from "@testing-library/react";
import type { SubagentDiscoverySnapshot } from "@assistant-ui/react-langchain";
import { describe, expect, it, vi } from "vitest";
import { TaskSubagentToolUI } from "@/assistant/subagents/TaskSubagentToolUI";

const snapshot: SubagentDiscoverySnapshot = { id: "call-task", name: "knowledge-graph-researcher", namespace: ["tools:call-task"], parentId: null, depth: 0, status: "running", taskInput: "Research timber", startedAt: new Date(), completedAt: null };
const mocks = vi.hoisted(() => ({ subagents: new Map<string, SubagentDiscoverySnapshot>(), stream: { threadId: "thread-1" } }));
vi.mock("@assistant-ui/react-langchain", async () => { const actual = await vi.importActual<typeof import("@assistant-ui/react-langchain")>("@assistant-ui/react-langchain"); return { ...actual, useLangChainSubagents: () => mocks.subagents, useLangChainStream: () => mocks.stream }; });
vi.mock("@/assistant/subagents/SubagentTranscript", () => ({ SubagentTranscript: ({ subagent }: { subagent: SubagentDiscoverySnapshot }) => <div>{subagent.name} transcript</div> }));
describe("TaskSubagentToolUI", () => { it("matches a snapshot by task tool-call id", () => { mocks.subagents = new Map([["knowledge", snapshot]]); render(<TaskSubagentToolUI type="tool-call" toolCallId="call-task" toolName="task" args={{ description: "fallback" }} argsText='{}' status={{ type: "running" }} addResult={vi.fn()} resume={vi.fn()} respondToApproval={vi.fn()} />); expect(screen.getByText("knowledge-graph-researcher transcript")).toBeInTheDocument(); }); });
