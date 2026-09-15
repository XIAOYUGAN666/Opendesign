import {
  formatTurnDuration,
  parseTurnActivity,
  parseTurnActivityBoundary,
} from "@/lib/agent-server/turn-activity-contract";

const running = {
  schemaVersion: 1,
  activityId: "activity-1",
  initialRunId: "run-1",
  userMessageId: "user-1",
  assistantMessageId: null,
  boundaryParentMessageId: null,
  status: "running",
  startedAt: "2026-09-14T04:00:00.123Z",
  hasToolActivity: false,
  elapsedKind: "graph_wall_clock",
  includesApprovalWait: true,
} as const;

const completed = {
  ...running,
  assistantMessageId: "assistant-1",
  boundaryParentMessageId: "assistant-2",
  status: "completed",
  hasToolActivity: true,
  completedAt: "2026-09-14T04:05:32.999Z",
  elapsedMs: 332999,
} as const;

describe("turn activity contract", () => {
  it("accepts Python-produced camel-case running and completed values", () => {
    expect(parseTurnActivity(running)).toEqual({
      status: "valid",
      value: running,
    });
    expect(parseTurnActivity(completed)).toEqual({
      status: "valid",
      value: completed,
    });
  });

  it.each([
    { ...running, activityId: "" },
    { ...running, activityId: "x\u0000" },
    { ...running, activityId: "x".repeat(513) },
    { ...running, startedAt: "2026-09-14T04:00:00+00:00" },
    { ...running, startedAt: "2026-02-30T04:00:00.000Z" },
    { ...running, elapsedMs: 1 },
    { ...completed, elapsedMs: -1 },
    { ...completed, elapsedMs: 1.5 },
    { ...completed, elapsedMs: Number.MAX_SAFE_INTEGER + 1 },
    { ...completed, extra: true },
  ])("rejects malformed values", (value) => {
    expect(parseTurnActivity(value)).toEqual({ status: "invalid" });
  });

  it("recognizes only exact completed boundary data parts", () => {
    expect(
      parseTurnActivityBoundary({
        type: "data",
        name: "turn_activity_boundary",
        data: completed,
      }),
    ).toEqual({ status: "valid", value: completed });
    expect(
      parseTurnActivityBoundary({
        type: "data",
        name: "other",
        data: completed,
      }),
    ).toEqual({ status: "invalid" });
    expect(
      parseTurnActivityBoundary({
        type: "data",
        name: "turn_activity_boundary",
        data: running,
      }),
    ).toEqual({ status: "invalid" });
  });

  it.each([
    [0, "0s", "0 秒"],
    [32_999, "32s", "32 秒"],
    [332_999, "5m 32s", "5 分 32 秒"],
    [3_932_999, "1h 05m 32s", "1 小时 5 分 32 秒"],
  ])("formats server duration %s", (milliseconds, compact, accessible) => {
    expect(formatTurnDuration(milliseconds)).toEqual({ compact, accessible });
  });

  it.each([-1, 1.5, Number.MAX_SAFE_INTEGER + 1, Number.NaN])(
    "omits invalid duration %s",
    (value) => expect(formatTurnDuration(value)).toBeUndefined(),
  );
});
