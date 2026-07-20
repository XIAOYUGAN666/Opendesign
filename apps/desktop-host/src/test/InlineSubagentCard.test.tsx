import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { SubagentDiscoverySnapshot } from "@assistant-ui/react-langchain";
import { describe, expect, it } from "vitest";
import { InlineSubagentCard } from "@/assistant/subagents/InlineSubagentCard";

const snapshot = (status: SubagentDiscoverySnapshot["status"]): SubagentDiscoverySnapshot => ({
  id: "call-task", name: "knowledge-graph-researcher", namespace: ["tools:execution"], parentId: null, depth: 0, status,
  taskInput: "Research timber member constraints", output: status === "complete" ? "research summary" : undefined,
  error: status === "error" ? "query failed" : undefined,
  startedAt: new Date("2026-07-11T00:00:00Z"), completedAt: status === "running" ? null : new Date("2026-07-11T00:00:02Z"),
});

describe("InlineSubagentCard", () => {
  it("starts open while running, auto-collapses once, then respects the user", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<InlineSubagentCard subagent={snapshot("running")} taskStatus={{ type: "running" }}><div>full trace</div></InlineSubagentCard>);
    const trigger = screen.getByRole("button", { name: /knowledge-graph-researcher/i });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    rerender(<InlineSubagentCard subagent={snapshot("complete")} taskStatus={{ type: "complete" }}><div>full trace</div></InlineSubagentCard>);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    rerender(<InlineSubagentCard subagent={snapshot("complete")} taskStatus={{ type: "complete" }}><div>full trace</div></InlineSubagentCard>);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    rerender(<InlineSubagentCard subagent={snapshot("error")} taskStatus={{ type: "incomplete", reason: "error", error: "query failed" }}><div>full trace</div></InlineSubagentCard>);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByText("full trace")).toHaveLength(1);
  });
  it("keeps error and cancelled cards open", () => {
    const { rerender } = render(<InlineSubagentCard subagent={snapshot("error")} taskStatus={{ type: "incomplete", reason: "error", error: "query failed" }}><div>error trace</div></InlineSubagentCard>);
    expect(screen.getByRole("button")).toHaveAttribute("aria-expanded", "true");
    rerender(<InlineSubagentCard subagent={snapshot("complete")} taskStatus={{ type: "incomplete", reason: "cancelled" }}><div>cancelled trace</div></InlineSubagentCard>);
    expect(screen.getByRole("status")).toHaveTextContent("cancelled");
  });
});
