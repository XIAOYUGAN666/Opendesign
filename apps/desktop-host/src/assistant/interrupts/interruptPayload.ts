export type GovernanceDecisionType = "approve" | "edit" | "reject" | "respond";

export type GovernanceDecision =
  | { type: "approve" }
  | {
      type: "edit";
      edited_action: {
        name: string;
        args: Record<string, unknown>;
      };
    }
  | { type: "reject"; feedback?: string; message?: string }
  | { type: "respond"; response: string };

export type GovernanceInterruptPayload = {
  version: number;
  interruptId: string;
  threadId: string;
  runId: string;
  toolCallId: string;
  toolName: string;
  capabilityId: string;
  providerId: string;
  action: string;
  risks: string[];
  policyId: string;
  policyVersion: number | string;
  allowedDecisions: GovernanceDecisionType[];
  requireReason: string;
  arguments: Record<string, unknown>;
  argsSummary?: string;
  assumptions?: string[];
  riskLevel?: "low" | "medium" | "high" | "forbidden";
  runtimeRevision: number;
  display?: {
    title: string;
    description?: string;
  };
};

export type GovernanceResumeCommand = {
  resume: {
    decisions: GovernanceDecision[];
    runtimeRevision: number;
  };
};

const DECISIONS = new Set<GovernanceDecisionType>([
  "approve",
  "edit",
  "reject",
  "respond",
]);

export function parseGovernanceInterruptPayload(
  value: unknown,
): GovernanceInterruptPayload | null {
  const payload = readObject(value);
  if (!payload) return null;

  const allowedDecisions = readDecisionArray(payload.allowedDecisions);
  const risks = readStringArray(payload.risks);
  const args = readObject(payload.arguments);
  if (!allowedDecisions || !risks || !args) return null;
  if (typeof payload.version !== "number" || payload.version < 1) return null;
  if (typeof payload.runtimeRevision !== "number" || payload.runtimeRevision < 0) {
    return null;
  }
  if (
    !isNonEmptyString(payload.interruptId) ||
    !isNonEmptyString(payload.threadId) ||
    !isNonEmptyString(payload.runId) ||
    !isNonEmptyString(payload.toolCallId) ||
    !isNonEmptyString(payload.toolName) ||
    !isNonEmptyString(payload.capabilityId) ||
    !isNonEmptyString(payload.providerId) ||
    !isNonEmptyString(payload.action) ||
    !isNonEmptyString(payload.policyId) ||
    !isNonEmptyString(payload.requireReason)
  ) {
    return null;
  }
  if (
    typeof payload.policyVersion !== "number" &&
    !isNonEmptyString(payload.policyVersion)
  ) {
    return null;
  }

  const display = readDisplay(payload.display);
  if (payload.display !== undefined && !display) return null;

  return {
    version: payload.version,
    interruptId: payload.interruptId,
    threadId: payload.threadId,
    runId: payload.runId,
    toolCallId: payload.toolCallId,
    toolName: payload.toolName,
    capabilityId: payload.capabilityId,
    providerId: payload.providerId,
    action: payload.action,
    risks,
    policyId: payload.policyId,
    policyVersion: payload.policyVersion,
    allowedDecisions,
    requireReason: payload.requireReason,
    arguments: args,
    ...(typeof payload.argsSummary === "string"
      ? { argsSummary: payload.argsSummary }
      : {}),
    ...(Array.isArray(payload.assumptions)
      ? { assumptions: payload.assumptions.filter(isNonEmptyString) }
      : {}),
    ...(payload.riskLevel === "low" ||
    payload.riskLevel === "medium" ||
    payload.riskLevel === "high" ||
    payload.riskLevel === "forbidden"
      ? { riskLevel: payload.riskLevel }
      : {}),
    runtimeRevision: payload.runtimeRevision,
    ...(display ? { display } : {}),
  };
}

export function interruptPayloadFromState(
  interrupt: unknown,
): GovernanceInterruptPayload | null {
  const interruptObject = readObject(interrupt);
  return parseGovernanceInterruptPayload(interruptObject?.value ?? interrupt);
}

export function buildGovernanceResumeCommand(
  payload: GovernanceInterruptPayload,
  decision: GovernanceDecision,
): GovernanceResumeCommand {
  return {
    resume: {
      decisions: [decision],
      runtimeRevision: payload.runtimeRevision,
    },
  };
}

function readObject(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function readStringArray(value: unknown): string[] | null {
  if (!Array.isArray(value) || value.length === 0) return null;
  const strings = value.filter(isNonEmptyString);
  if (strings.length !== value.length) return null;
  return Array.from(new Set(strings));
}

function readDecisionArray(value: unknown): GovernanceDecisionType[] | null {
  if (!Array.isArray(value) || value.length === 0) return null;
  const decisions = value.filter(
    (item): item is GovernanceDecisionType =>
      typeof item === "string" && DECISIONS.has(item as GovernanceDecisionType),
  );
  if (decisions.length !== value.length) return null;
  return Array.from(new Set(decisions));
}

function readDisplay(value: unknown) {
  if (value === undefined) return undefined;
  const display = readObject(value);
  if (!display || !isNonEmptyString(display.title)) return null;
  if (
    display.description !== undefined &&
    typeof display.description !== "string"
  ) {
    return null;
  }
  return {
    title: display.title,
    ...(display.description !== undefined
      ? { description: display.description }
      : {}),
  };
}
