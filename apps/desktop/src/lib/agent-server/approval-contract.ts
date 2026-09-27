import type {
  ApprovalActionRequest,
  ApprovalInterruptResponse,
} from "./generated/approval-contract";
export type { ApprovalInterruptResponse } from "./generated/approval-contract";
export type ApprovalAction = ApprovalActionRequest;
export type ApprovalOptionId = ApprovalAction["allowed_options"][number];
export type ApprovalInterruptPayload = Readonly<{
  actions: readonly ApprovalAction[];
}>;
export type ApprovalInterrupt = Readonly<{
  interruptId: string;
  payload: ApprovalInterruptPayload;
}>;
export type ApprovalInterruptParseResult =
  { status: "valid"; interrupt: ApprovalInterrupt } | { status: "invalid" };

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function keys(
  value: Record<string, unknown>,
  required: string[],
  optional: string[] = [],
) {
  return (
    required.every((key) => Object.hasOwn(value, key)) &&
    Object.keys(value).every(
      (key) => required.includes(key) || optional.includes(key),
    )
  );
}
function text(value: unknown, maximum: number): value is string {
  return (
    typeof value === "string" &&
    [...value].length > 0 &&
    [...value].length <= maximum &&
    [...value].every((char) => {
      const code = char.codePointAt(0)!;
      return code >= 32 && code !== 127;
    })
  );
}
function hash(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
}
function option(value: unknown): value is ApprovalOptionId {
  return value === "deny" || value === "once" || value === "thread";
}
function action(value: unknown): value is ApprovalAction {
  if (
    !record(value) ||
    !keys(
      value,
      ["tool_call_id", "action_hash", "display", "reason", "allowed_options"],
      ["grant_descriptor"],
    )
  )
    return false;
  const display = value.display;
  const options = value.allowed_options;
  if (
    !text(value.tool_call_id, 256) ||
    !hash(value.action_hash) ||
    !text(value.reason, 240) ||
    !record(display) ||
    !keys(display, ["title", "summary"], ["detail"]) ||
    !text(display.title, 80) ||
    !text(display.summary, 240) ||
    (display.detail != null && !text(display.detail, 512)) ||
    !Array.isArray(options) ||
    options.length < 1 ||
    options.length > 3 ||
    !options.every(option) ||
    new Set(options).size !== options.length ||
    !options.includes("deny")
  )
    return false;
  const grant = value.grant_descriptor;
  if (options.includes("thread") !== (grant != null)) return false;
  return (
    grant == null ||
    (record(grant) &&
      keys(grant, ["descriptor_hash", "display"]) &&
      hash(grant.descriptor_hash) &&
      text(grant.display, 240))
  );
}

export function parseApprovalInterrupt(interrupt: {
  readonly id?: string;
  readonly value?: unknown;
}): ApprovalInterruptParseResult {
  const value = interrupt.value;
  if (
    !text(interrupt.id, 512) ||
    !record(value) ||
    !keys(
      value,
      ["actionRequests", "reviewConfigs"],
      ["action_requests", "review_configs"],
    ) ||
    !Array.isArray(value.actionRequests) ||
    !Array.isArray(value.reviewConfigs) ||
    value.actionRequests.length < 1 ||
    value.actionRequests.length > 16 ||
    value.actionRequests.length !== value.reviewConfigs.length
  ) {
    return { status: "invalid" };
  }
  const actions: ApprovalAction[] = [];
  // useLangChainInterrupts exposes the SDK's canonical camelCase projection.
  // Its accompanying Python aliases are SDK-owned, never a second input path.
  for (let index = 0; index < value.actionRequests.length; index++) {
    const request: unknown = value.actionRequests[index];
    const config: unknown = value.reviewConfigs[index];
    if (
      !record(request) ||
      !keys(request, ["name", "args"], ["description", "action_name"]) ||
      !text(request.name, 256) ||
      !action(request.args) ||
      (request.description !== undefined && !text(request.description, 240)) ||
      !record(config) ||
      !keys(
        config,
        ["action_name", "allowedDecisions"],
        ["allowed_decisions"],
      ) ||
      config.action_name !== request.name ||
      JSON.stringify(config.allowedDecisions) !==
        JSON.stringify(["approve", "reject"])
    )
      return { status: "invalid" };
    actions.push(request.args);
  }
  if (new Set(actions.map((item) => item.tool_call_id)).size !== actions.length)
    return { status: "invalid" };
  return {
    status: "valid",
    interrupt: { interruptId: interrupt.id, payload: { actions } },
  };
}

export function buildApprovalResponse(
  interrupt: ApprovalInterrupt,
  selections: ReadonlyMap<string, ApprovalOptionId>,
): ApprovalInterruptResponse {
  if (selections.size !== interrupt.payload.actions.length)
    throw new Error("审批选择不完整");
  const grant_requests: string[] = [];
  const decisions = interrupt.payload.actions.map((item) => {
    const optionId = selections.get(item.tool_call_id);
    if (!optionId || !item.allowed_options.includes(optionId))
      throw new Error("审批选择无效");
    if (optionId === "thread") grant_requests.push(item.tool_call_id);
    return {
      type: optionId === "deny" ? ("reject" as const) : ("approve" as const),
    };
  });
  return grant_requests.length ? { decisions, grant_requests } : { decisions };
}
