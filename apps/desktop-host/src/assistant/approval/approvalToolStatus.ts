import type {
  ApprovalEvaluation,
  HumanApprovalResolution,
} from "./types";

export type ApprovalExecutionStatus =
  | "queued"
  | "waiting_approval"
  | "running"
  | "succeeded"
  | "failed"
  | "blocked"
  | "denied"
  | "cancelled"
  | "interrupted"
  | "neutral";

export type ApprovalToolStatusProjection = {
  toolName: string;
  execution: ApprovalExecutionStatus;
  executionLabel: string;
  approvalSummary?: string;
};

type RawToolStatus = {
  type: "running" | "complete" | "incomplete" | "requires-action";
  reason?: string;
};

function exactOne<T>(values: readonly T[]): T | "duplicate" | undefined {
  if (values.length === 1) return values[0];
  return values.length > 1 ? "duplicate" : undefined;
}

function sanitizedReason(reason: string): string {
  const normalized = reason.replace(/[\r\n\t]+/g, " ").replace(/\s+/g, " ").trim();
  return normalized.length > 120 ? `${normalized.slice(0, 117)}…` : normalized;
}

function executionFromRaw(
  rawStatus: RawToolStatus,
  isError: boolean,
): Pick<ApprovalToolStatusProjection, "execution" | "executionLabel"> {
  if (rawStatus.type === "incomplete") {
    return rawStatus.reason === "cancelled"
      ? { execution: "cancelled", executionLabel: "Cancelled" }
      : { execution: "interrupted", executionLabel: "Interrupted" };
  }
  if (rawStatus.type === "running") {
    return { execution: "running", executionLabel: "Running" };
  }
  if (rawStatus.type === "complete") {
    return isError
      ? { execution: "failed", executionLabel: "Execution failed" }
      : { execution: "succeeded", executionLabel: "Completed" };
  }
  return { execution: "queued", executionLabel: "Queued" };
}

export function projectApprovalToolStatus({
  toolCallId,
  toolName,
  rawStatus,
  isError,
  evaluations,
  resolutions,
}: {
  toolCallId: string;
  toolName: string;
  rawStatus: RawToolStatus;
  isError: boolean;
  evaluations: readonly ApprovalEvaluation[];
  resolutions: readonly HumanApprovalResolution[];
}): ApprovalToolStatusProjection {
  const evaluation = exactOne(
    evaluations.filter((candidate) => candidate.tool_call_id === toolCallId),
  );
  const resolution = exactOne(
    resolutions.filter((candidate) => candidate.tool_call_id === toolCallId),
  );
  const raw = executionFromRaw(rawStatus, isError);

  if (evaluation === "duplicate" || resolution === "duplicate") {
    return { toolName, execution: "neutral", executionLabel: "Status pending recovery" };
  }

  const nativeToolName = evaluation?.tool_name ?? toolName;
  const automaticSummary = evaluation
    ? evaluation.outcome === "auto_allow"
      ? evaluation.mode === "skip"
        ? `Skip allowed · ${nativeToolName}`
        : `Auto approved · ${nativeToolName}`
      : evaluation.outcome === "auto_deny" || evaluation.outcome === "blocked"
        ? evaluation.mode === "auto"
          ? `Auto blocked · ${sanitizedReason(evaluation.reason)}`
          : `Blocked · ${sanitizedReason(evaluation.reason)}`
        : undefined
    : undefined;

  if (raw.execution === "cancelled" || raw.execution === "interrupted") {
    return { toolName: nativeToolName, approvalSummary: automaticSummary, ...raw };
  }

  if (resolution?.decision === "reject") {
    return {
      toolName: nativeToolName,
      approvalSummary: "Denied · Not executed",
      execution: "denied",
      executionLabel: "Denied · Not executed",
    };
  }

  if (
    evaluation &&
    (evaluation.outcome === "auto_deny" || evaluation.outcome === "blocked")
  ) {
    return {
      toolName: nativeToolName,
      approvalSummary: automaticSummary,
      execution: "blocked",
      executionLabel: "Blocked · Not executed",
    };
  }

  if (
    evaluation &&
    evaluation.outcome === "human_required" &&
    !resolution &&
    rawStatus.type === "requires-action"
  ) {
    return {
      toolName: nativeToolName,
      execution: "waiting_approval",
      executionLabel: "Waiting for approval",
    };
  }

  const humanSummary =
    evaluation?.outcome === "human_required" &&
    resolution?.decision === "approve"
      ? `User approved · ${nativeToolName}`
      : undefined;

  return {
    toolName: nativeToolName,
    ...(automaticSummary || humanSummary
      ? { approvalSummary: automaticSummary ?? humanSummary }
      : {}),
    ...raw,
  };
}
