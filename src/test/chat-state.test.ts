import { describe, expect, it } from "vitest";

import {
  agentTaskStats,
  agentTaskStatusLabel,
  agentTaskVisualStatus,
  backgroundTaskStatusLabel,
  normalizeBackgroundTasks,
  normalizeAgentTasks,
  normalizeAgentTodos,
} from "../features/chat/lib/agentState";

describe("chat agent state helpers", () => {
  it("normalizes agent todos and rejects malformed entries", () => {
    expect(
      normalizeAgentTodos([
        { content: "Read plan", status: "completed" },
        { content: "Implement refactor", status: "in_progress" },
        { content: "", status: "pending" },
        { content: "Bad status", status: "paused" },
        null,
      ]),
    ).toEqual([
      { content: "Read plan", status: "completed" },
      { content: "Implement refactor", status: "in_progress" },
    ]);
  });

  it("normalizes persistent tasks and derives blocked status from dependencies", () => {
    const tasks = normalizeAgentTasks([
      {
        id: "task_done",
        subject: "Finish dependency",
        status: "completed",
        owner: "codex",
        blocked_by: [],
        updated_at: "2026-06-03T00:00:00Z",
      },
      {
        id: "task_ready",
        subject: "Ready task",
        status: "pending",
        blocked_by: ["task_done"],
      },
      {
        id: "task_blocked",
        subject: "Blocked task",
        status: "pending",
        blocked_by: ["task_missing"],
      },
      { id: "bad", subject: "Bad task", status: "paused" },
    ]);

    expect(tasks).toHaveLength(3);
    expect(agentTaskVisualStatus(tasks[1])).toBe("pending");
    expect(agentTaskVisualStatus(tasks[2])).toBe("blocked");
    expect(agentTaskStatusLabel(tasks[2])).toBe("阻塞");
    expect(tasks[2].blockedBy).toEqual(["task_missing"]);
  });

  it("counts persistent tasks by visual status", () => {
    const stats = agentTaskStats(
      normalizeAgentTasks([
        { id: "a", subject: "A", status: "pending", blocked_by: [] },
        { id: "b", subject: "B", status: "pending", blocked_by: ["missing"] },
        { id: "c", subject: "C", status: "in_progress", blocked_by: [] },
        { id: "d", subject: "D", status: "completed", blocked_by: [] },
      ]),
    );

    expect(stats).toEqual({
      all: 4,
      pending: 1,
      blocked: 1,
      in_progress: 1,
      completed: 1,
    });
  });

  it("normalizes background tasks and labels their status", () => {
    const tasks = normalizeBackgroundTasks([
      {
        id: "bg_1",
        tool_name: "task",
        summary: "Inspect project setup",
        status: "running",
        created_at: "2026-06-03T00:00:00Z",
      },
      {
        id: "bg_2",
        toolName: "task",
        summary: "Check docs",
        status: "completed",
        output: "Done",
      },
      { id: "bad", tool_name: "task", summary: "Bad", status: "queued" },
    ]);

    expect(tasks).toHaveLength(2);
    expect(tasks[0].toolName).toBe("task");
    expect(tasks[0].createdAt).toBe("2026-06-03T00:00:00Z");
    expect(backgroundTaskStatusLabel(tasks[0])).toBe("后台运行中");
    expect(backgroundTaskStatusLabel(tasks[1])).toBe("后台已完成");
  });
});
