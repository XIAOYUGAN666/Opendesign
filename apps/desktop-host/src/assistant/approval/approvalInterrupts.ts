import type {
  ApprovalDraftDecision,
  ApprovalEvaluation,
  ApprovalScopeAction,
  TaskApprovalGrant,
} from "./types";
import type { LangGraphInterrupt } from "../interrupts/useResolvedLangGraphInterrupts";

export type { ApprovalDraftDecision, ApprovalScopeAction } from "./types";

export type ApprovalDecision = { type: "approve" } | { type: "reject" };

export type PendingToolCall = {
  id: string;
  name: string;
  args: Record<string, unknown>;
};

export type ApprovalAction = {
  id: string;
  interruptId: string;
  actionIndex: number;
  toolCallId: string;
  toolName: string;
  args: Record<string, unknown>;
  description?: string;
  evaluation: ApprovalEvaluation;
  allowedDecisions: readonly ("approve" | "reject")[];
};

export type ApprovalRecoveryError = {
  interruptId?: string;
  message: string;
};

export type ApprovalProjection = {
  actions: readonly ApprovalAction[];
  errors: readonly ApprovalRecoveryError[];
};

export type InterruptDecisionList = {
  interruptId: string;
  decisions: readonly ApprovalDecision[];
};

export type ResumeSubmission = {
  command: {
    resume: Record<string, { decisions: readonly ApprovalDecision[] }>;
    update?: { task_approval_grants: readonly TaskApprovalGrant[] };
  };
  multitaskStrategy: "reject";
};

type HitlActionRequest = {
  name: string;
  args: Record<string, unknown>;
  description?: string;
};

type HitlReviewConfig = {
  actionName: string;
  allowedDecisions: readonly ("approve" | "reject")[];
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stableJson(value: unknown): string | undefined {
  const sort = (entry: unknown): unknown => {
    if (Array.isArray(entry)) return entry.map(sort);
    if (!isRecord(entry)) return entry;
    return Object.fromEntries(
      Object.keys(entry)
        .sort()
        .map((key) => [key, sort(entry[key])]),
    );
  };

  try {
    return JSON.stringify(sort(value));
  } catch {
    return undefined;
  }
}

function payloadFrom(value: unknown): Record<string, unknown> | undefined {
  if (!isRecord(value)) return undefined;
  return isRecord(value.payload) ? value.payload : value;
}

function arrayProperty(
  value: Record<string, unknown>,
  snakeCase: string,
  camelCase: string,
): readonly unknown[] {
  const property = value[snakeCase] ?? value[camelCase];
  return Array.isArray(property) ? property : [];
}

function actionRequestsFrom(payload: Record<string, unknown>):
  | readonly HitlActionRequest[]
  | undefined {
  const requests = arrayProperty(payload, "action_requests", "actionRequests");
  if (requests.length === 0) return undefined;

  const normalized: HitlActionRequest[] = [];
  for (const request of requests) {
    if (!isRecord(request) || typeof request.name !== "string" || !isRecord(request.args)) {
      return undefined;
    }
    normalized.push({
      name: request.name,
      args: request.args,
      ...(typeof request.description === "string"
        ? { description: request.description }
        : {}),
    });
  }
  return normalized;
}

function reviewConfigsFrom(payload: Record<string, unknown>):
  | readonly HitlReviewConfig[]
  | undefined {
  const configs = arrayProperty(payload, "review_configs", "reviewConfigs");
  if (configs.length === 0) return undefined;

  const normalized: HitlReviewConfig[] = [];
  for (const config of configs) {
    if (!isRecord(config)) return undefined;
    const actionName = config.action_name ?? config.actionName;
    const allowed = arrayProperty(config, "allowed_decisions", "allowedDecisions");
    if (
      typeof actionName !== "string" ||
      allowed.length === 0 ||
      !allowed.every((item) => item === "approve" || item === "reject")
    ) {
      return undefined;
    }
    normalized.push({
      actionName,
      allowedDecisions: allowed as readonly ("approve" | "reject")[],
    });
  }
  return normalized;
}

function checkpointIdentity(interrupt: LangGraphInterrupt): string | undefined {
  if (interrupt.checkpointId) return interrupt.checkpointId;
  if (interrupt.namespace && interrupt.namespace.length > 0) {
    return interrupt.namespace.join("/");
  }
  return interrupt.id;
}

function grantKey(grant: TaskApprovalGrant): string {
  return `${grant.connector_instance_id}\u0000${grant.tool_name}`;
}

/**
 * Strictly pairs official HITL actions to their original pending tool calls.
 * A malformed or stale checkpoint is deliberately non-resumable instead of
 * guessing a connector/tool identity.
 */
export function projectApprovalInterrupts({
  interrupts,
  evaluations,
  toolCalls,
}: {
  interrupts: readonly LangGraphInterrupt[];
  evaluations: readonly ApprovalEvaluation[];
  toolCalls: readonly PendingToolCall[];
}): ApprovalProjection {
  const actions: ApprovalAction[] = [];
  const errors: ApprovalRecoveryError[] = [];
  const evaluationsByCallId = new Map<string, ApprovalEvaluation>();

  for (const evaluation of evaluations) {
    if (evaluationsByCallId.has(evaluation.tool_call_id)) {
      errors.push({
        message: "审批状态不完整：同一工具调用出现多个评估记录。请刷新后重试。",
      });
    } else {
      evaluationsByCallId.set(evaluation.tool_call_id, evaluation);
    }
  }

  for (const interrupt of interrupts) {
    const interruptId = interrupt.id;
    const checkpoint = checkpointIdentity(interrupt);
    const payload = payloadFrom(interrupt.value);
    const requests = payload && actionRequestsFrom(payload);
    const configs = payload && reviewConfigsFrom(payload);

    if (!interruptId || !checkpoint || !requests || !configs || requests.length !== configs.length) {
      errors.push({
        ...(interruptId ? { interruptId } : {}),
        message: "无法恢复此审批：中断数据不完整。请刷新任务后重试。",
      });
      continue;
    }

    const usedCallIds = new Set<string>();
    let invalid = false;
    const nextActions: ApprovalAction[] = [];

    for (const [actionIndex, request] of requests.entries()) {
      const config = configs[actionIndex];
      if (!config || config.actionName !== request.name) {
        invalid = true;
        break;
      }

      const argsJson = stableJson(request.args);
      const candidate = toolCalls.find((toolCall) => {
        if (usedCallIds.has(toolCall.id) || toolCall.name !== request.name) return false;
        return argsJson !== undefined && stableJson(toolCall.args) === argsJson;
      });
      const evaluation = candidate
        ? evaluationsByCallId.get(candidate.id)
        : undefined;

      if (
        !candidate ||
        !evaluation ||
        evaluation.adapter_tool_name !== request.name ||
        evaluation.outcome !== "human_required"
      ) {
        invalid = true;
        break;
      }

      usedCallIds.add(candidate.id);
      nextActions.push({
        id: `${checkpoint}:${interruptId}:${actionIndex}`,
        interruptId,
        actionIndex,
        toolCallId: candidate.id,
        toolName: evaluation.tool_name,
        args: request.args,
        ...(request.description ? { description: request.description } : {}),
        evaluation,
        allowedDecisions: config.allowedDecisions,
      });
    }

    if (invalid) {
      errors.push({
        interruptId,
        message: "无法安全匹配待审批工具。请刷新任务后重试，不会执行任何工具。",
      });
      continue;
    }
    actions.push(...nextActions);
  }

  return { actions, errors };
}

/** Builds the sole resume command used by the approval dock. */
export function buildResumeSubmission(
  decisionLists: readonly InterruptDecisionList[],
  existingTaskGrants: readonly TaskApprovalGrant[],
  selectedTaskGrants: readonly TaskApprovalGrant[],
): ResumeSubmission {
  if (decisionLists.length === 0) {
    throw new Error("At least one interrupt decision list is required.");
  }

  const resume: Record<string, { decisions: readonly ApprovalDecision[] }> = {};
  for (const list of decisionLists) {
    if (!list.interruptId || list.decisions.length === 0) {
      throw new Error("Interrupt decision lists cannot be empty.");
    }
    if (Object.hasOwn(resume, list.interruptId)) {
      throw new Error("Each interrupt may appear only once in a resume command.");
    }
    if (
      !list.decisions.every(
        (decision) => decision.type === "approve" || decision.type === "reject",
      )
    ) {
      throw new Error("Decisions must be approve or reject.");
    }
    resume[list.interruptId] = {
      decisions: list.decisions.map((decision) => ({ ...decision })),
    };
  }

  const command: ResumeSubmission["command"] = { resume };
  if (selectedTaskGrants.length > 0) {
    const merged = new Map<string, TaskApprovalGrant>();
    for (const grant of [...existingTaskGrants, ...selectedTaskGrants]) {
      if (!merged.has(grantKey(grant))) {
        merged.set(grantKey(grant), { ...grant });
      }
    }
    command.update = { task_approval_grants: [...merged.values()] };
  }

  return { command, multitaskStrategy: "reject" };
}
