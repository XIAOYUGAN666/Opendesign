jest.mock("@assistant-ui/react", () => ({
  MessagePrimitive: {},
  useAuiState: jest.fn(),
}));
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterrupts: jest.fn(),
  useLangChainState: jest.fn(),
  useLangChainSubagents: () => new Map(),
  useLangChainStream: () => undefined,
}));
jest.mock("@langchain/react", () => ({
  useMessages: () => [],
  useToolCalls: () => [],
}));
jest.mock("@/components/assistant-ui/elements/thread.aui", () => ({
  AssistantMessageShell: () => null,
  DefaultAssistantMessage: () => null,
}));
jest.mock("@/components/assistant-ui/elements/file", () => ({
  File: () => null,
}));
jest.mock("@/components/assistant-ui/elements/image", () => ({
  Image: () => null,
}));
jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: () => null,
}));
jest.mock("@/components/assistant-ui/elements/streaming-text.aui", () => ({
  StreamingTextPart: () => null,
}));
jest.mock("@/components/assistant-ui/elements/tool-fallback.aui", () => ({}));
jest.mock("@/components/chat/knowledge-citation-text-part", () => ({
  KnowledgeCitationTextPart: () => null,
}));
jest.mock("@/components/chat/knowledge-citation-text", () => ({
  KnowledgeCitationContext: jest
    .requireActual<typeof import("react")>("react")
    .createContext(null),
}));

import {
  getActivityPresentationStatus,
  SETTLED_ACTIVITY_LABEL,
  partitionTurnActivityMessage,
} from "@/components/chat/turn-activity-presentation";

describe("activity presentation status", () => {
  it("stops the elapsed timer when the official assistant message is terminal", () => {
    expect(getActivityPresentationStatus("running", false)).toBe("settled");
    expect(getActivityPresentationStatus("running", true)).toBe("running");
    expect(getActivityPresentationStatus("completed", false)).toBe("completed");
    expect(SETTLED_ACTIVITY_LABEL).toBe("状态未确认");
  });
});

const completed = {
  schemaVersion: 1,
  activityId: "activity-1",
  initialRunId: "run-1",
  userMessageId: "user-1",
  assistantMessageId: "assistant-1",
  boundaryParentMessageId: "assistant-1",
  status: "completed",
  startedAt: "2026-09-14T04:00:00.000Z",
  hasToolActivity: true,
  completedAt: "2026-09-14T04:00:05.000Z",
  elapsedMs: 5000,
  elapsedKind: "graph_wall_clock",
  includesApprovalWait: true,
} as const;

describe("partitionTurnActivityMessage", () => {
  it("keeps the knowledge child at the task index and answer outside activity", () => {
    const result = partitionTurnActivityMessage({
      messageId: "assistant-1",
      parts: [
        {
          type: "tool-call",
          toolCallId: "task-1",
          toolName: "task",
          args: {
            description: "Question",
            subagent_type: "knowledge-researcher",
          },
          status: { type: "complete" },
        },
        { type: "data", name: "turn_activity_boundary", data: completed },
        { type: "text", text: "grounded answer" },
      ] as never,
      state: completed,
    });
    expect(result.status).toBe("timeline");
    if (result.status !== "timeline") return;
    expect(result.value.segments[0]).toMatchObject({
      id: "task-1",
      chip: "知识库研究员",
      partIndices: [0],
    });
    expect(result.value.finalPartIndices).toEqual([2]);
  });
  it("keeps an earlier completed timeline after a later user turn replaces current state", () => {
    const result = partitionTurnActivityMessage({
      messageId: "assistant-1",
      parts: [
        {
          type: "tool-call",
          toolCallId: "tool-1",
          toolName: "write_todos",
          status: { type: "complete" },
        },
        { type: "data", name: "turn_activity_boundary", data: completed },
        { type: "text", text: "first answer" },
      ] as never,
      state: {
        ...completed,
        activityId: "activity-2",
        userMessageId: "user-2",
        assistantMessageId: "assistant-2",
        boundaryParentMessageId: "assistant-2",
        elapsedMs: 9000,
      },
    });
    expect(result.status).toBe("timeline");
    if (result.status !== "timeline") return;
    expect(result.value.activity.activityId).toBe("activity-1");
    expect(result.value.activity.elapsedMs).toBe(5000);
    expect(result.value.finalPartIndices).toEqual([2]);
  });

  it("partitions process parts before one marker and keeps final answer outside", () => {
    const parts = [
      { type: "reasoning", text: "plan" },
      {
        type: "tool-call",
        toolCallId: "tool-1",
        toolName: "search",
        status: { type: "complete" },
      },
      { type: "data", name: "turn_activity_boundary", data: completed },
      { type: "reasoning", text: "transition" },
      { type: "text", text: "answer" },
    ] as never;
    const result = partitionTurnActivityMessage({
      messageId: "assistant-1",
      parts,
      state: completed,
    });
    expect(result.status).toBe("timeline");
    if (result.status !== "timeline") return;
    expect(result.value.activityPartIndices).toEqual([0, 1, 3]);
    expect(result.value.finalPartIndices).toEqual([4]);
    expect(result.value.markerIndex).toBe(2);
    expect(result.value.segments).toHaveLength(1);
    expect(result.value.segments[0]).toMatchObject({
      id: "tool-1",
      chip: "search",
      partIndices: [0, 1, 3],
    });
  });

  it.each([
    [
      { type: "data", name: "turn_activity_boundary", data: completed },
      {
        type: "tool-call",
        toolCallId: "tool-1",
        toolName: "search",
        status: { type: "complete" },
      },
    ],
    [
      {
        type: "tool-call",
        toolCallId: "",
        toolName: "search",
        status: { type: "running" },
      },
    ],
    [
      {
        type: "tool-call",
        toolCallId: "tool-1",
        toolName: "a",
        status: { type: "running" },
      },
      {
        type: "tool-call",
        toolCallId: "tool-1",
        toolName: "b",
        status: { type: "running" },
      },
    ],
  ])("fails open on malformed ordering or identities", (...parts) => {
    expect(
      partitionTurnActivityMessage({
        messageId: "assistant-1",
        parts: parts as never,
        state: completed,
      }),
    ).toEqual({ status: "fallback" });
  });

  it("treats matching running tool parts as current activity", () => {
    const running: Record<string, unknown> = {
      ...completed,
      status: "running",
    };
    delete running.completedAt;
    delete running.elapsedMs;
    const parts = [
      {
        type: "tool-call",
        toolCallId: "tool-1",
        toolName: "search",
        status: { type: "running" },
      },
    ] as never;
    const result = partitionTurnActivityMessage({
      messageId: "assistant-1",
      parts,
      state: running,
    });
    expect(result.status).toBe("timeline");
  });
});
