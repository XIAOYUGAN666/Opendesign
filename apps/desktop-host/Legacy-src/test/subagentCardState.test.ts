import { describe, expect, it } from "vitest";
import { automaticOpenForTransition, defaultOpenForStatus, resolveSubagentCardStatus, resolveToolTraceStatus } from "@/assistant/subagents/subagentCardState";

describe("subagent card state", () => {
  it("gives parent cancellation precedence over snapshot completion", () => {
    expect(resolveSubagentCardStatus({ type: "incomplete", reason: "cancelled" }, "complete")).toBe("cancelled");
  });
  it("maps errors, completion, and running without persisted state", () => {
    expect(resolveSubagentCardStatus({ type: "running" }, "error")).toBe("error");
    expect(resolveSubagentCardStatus({ type: "complete" }, "running")).toBe("complete");
    expect(resolveSubagentCardStatus({ type: "running" }, "running")).toBe("running");
    expect(resolveSubagentCardStatus({ type: "incomplete", reason: "error", error: "boom" }, "running")).toBe("error");
  });
  it("only collapses successful terminal states", () => {
    expect(defaultOpenForStatus("running")).toBe(true);
    expect(defaultOpenForStatus("complete")).toBe(false);
    expect(defaultOpenForStatus("error")).toBe(true);
    expect(defaultOpenForStatus("cancelled")).toBe(true);
    expect(automaticOpenForTransition("running", "complete")).toBe(false);
    expect(automaticOpenForTransition("running", "error")).toBe(true);
    expect(automaticOpenForTransition("running", "cancelled")).toBe(true);
    expect(automaticOpenForTransition("complete", "complete")).toBeUndefined();
  });
  it("applies the same success-only collapse rule to nested tools", () => {
    expect(resolveToolTraceStatus({ type: "running" })).toBe("running");
    expect(resolveToolTraceStatus({ type: "complete" })).toBe("complete");
    expect(resolveToolTraceStatus({ type: "incomplete", reason: "error", error: "x" })).toBe("error");
    expect(resolveToolTraceStatus({ type: "incomplete", reason: "cancelled" })).toBe("cancelled");
  });
});
