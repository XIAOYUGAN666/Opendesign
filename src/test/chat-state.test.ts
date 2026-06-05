import { describe, expect, it } from "vitest";

import {
  agentTaskStats,
  agentTaskStatusLabel,
  agentTaskVisualStatus,
  backgroundTaskStatusLabel,
  normalizeBackgroundTasks,
  normalizeAgentTasks,
  normalizeAgentTodos,
  normalizeTeamMembers,
  normalizeTeamMessages,
  normalizeTeamProtocols,
  teamMemberStatusLabel,
  teamProtocolStatusLabel,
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
        worktree: "feature-ready",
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
    expect(tasks[1].worktree).toBe("feature-ready");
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
        { id: "e", subject: "E", status: "failed", blocked_by: [] },
      ]),
    );

    expect(stats).toEqual({
      all: 5,
      pending: 1,
      blocked: 1,
      in_progress: 1,
      completed: 1,
      failed: 1,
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

  it("normalizes team members and messages from graph state", () => {
    const members = normalizeTeamMembers([
      {
        name: "alice",
        role: "backend reviewer",
        status: "active",
        updated_at: "2026-06-03T12:00:00Z",
      },
      {
        name: "bob",
        role: "tester",
        status: "completed",
        error: "",
      },
      { name: "bad", role: "bad", status: "paused" },
    ]);
    const messages = normalizeTeamMessages([
      {
        id: "team_msg_1",
        from_agent: "alice",
        to_agent: "lead",
        msg_type: "result",
        content: "Schema review complete.",
        consumed_at: "2026-06-03T12:01:00Z",
      },
      { id: "bad", from_agent: "alice", to_agent: "lead", msg_type: "result" },
    ]);

    expect(members).toHaveLength(2);
    expect(members[0].name).toBe("alice");
    expect(members[0].updatedAt).toBe("2026-06-03T12:00:00Z");
    expect(teamMemberStatusLabel(members[0])).toBe("协作中");
    expect(teamMemberStatusLabel(members[1])).toBe("已完成");
    expect(messages).toHaveLength(1);
    expect(messages[0].fromAgent).toBe("alice");
    expect(messages[0].type).toBe("result");
    expect(messages[0].content).toBe("Schema review complete.");
  });

  it("normalizes team protocol requests from graph state", () => {
    const protocols = normalizeTeamProtocols([
      {
        request_id: "team_req_1",
        type: "shutdown",
        sender: "lead",
        target: "alice",
        status: "pending",
        payload: "Please stop.",
        response_content: "",
        created_at: "2026-06-03T12:00:00Z",
      },
      {
        request_id: "team_req_2",
        type: "permission_approval",
        sender: "bob",
        target: "lead",
        status: "approved",
        payload: "{\"tool_name\":\"mcp__design__create_member\"}",
        response_content: "Proceed.",
      },
      { request_id: "bad", type: "unknown", sender: "a", target: "b", status: "pending" },
    ]);

    expect(protocols).toHaveLength(2);
    expect(protocols[0].requestId).toBe("team_req_1");
    expect(protocols[0].type).toBe("shutdown");
    expect(protocols[0].createdAt).toBe("2026-06-03T12:00:00Z");
    expect(teamProtocolStatusLabel(protocols[0])).toBe("等待响应");
    expect(protocols[1].type).toBe("permission_approval");
    expect(teamProtocolStatusLabel(protocols[1])).toBe("已批准");
  });
});
