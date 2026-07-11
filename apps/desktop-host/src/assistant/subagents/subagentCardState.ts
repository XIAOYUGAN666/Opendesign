import type { ToolCallMessagePartStatus } from "@assistant-ui/react";
import type { SubagentDiscoverySnapshot } from "@assistant-ui/react-langchain";

export type SubagentCardStatus = "running" | "complete" | "error" | "cancelled";

export function resolveSubagentCardStatus(taskStatus: ToolCallMessagePartStatus, snapshotStatus: SubagentDiscoverySnapshot["status"]): SubagentCardStatus {
  if (taskStatus.type === "incomplete" && taskStatus.reason === "cancelled") return "cancelled";
  if (snapshotStatus === "error" || taskStatus.type === "incomplete") return "error";
  if (snapshotStatus === "complete" || taskStatus.type === "complete") return "complete";
  return "running";
}

export function resolveToolTraceStatus(status: ToolCallMessagePartStatus): SubagentCardStatus {
  if (status.type === "complete") return "complete";
  if (status.type === "incomplete" && status.reason === "cancelled") return "cancelled";
  return status.type === "incomplete" ? "error" : "running";
}

export const defaultOpenForStatus = (status: SubagentCardStatus) => status !== "complete";
export function automaticOpenForTransition(previous: SubagentCardStatus, next: SubagentCardStatus): boolean | undefined {
  return previous === next ? undefined : defaultOpenForStatus(next);
}
