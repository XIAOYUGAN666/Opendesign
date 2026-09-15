jest.mock("@assistant-ui/react", () => ({
  MessagePrimitive: {},
  useAuiState: jest.fn(),
}));
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterrupts: jest.fn(),
  useLangChainState: jest.fn(),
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

import { partitionTurnActivityMessage } from "@/components/chat/turn-activity-presentation";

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
