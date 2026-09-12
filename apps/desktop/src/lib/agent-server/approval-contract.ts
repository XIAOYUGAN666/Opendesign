export type ApprovalOptionId = "deny" | "once" | "thread";
export type ApprovalAction = Readonly<{
  tool_call_id: string;
  action_hash: string;
  display: Readonly<{ title: string; summary: string; detail?: string | null }>;
  reason: string;
  allowed_options: readonly ApprovalOptionId[];
  grant_descriptor?: Readonly<{
    descriptor_hash: string;
    display: string;
  }> | null;
}>;
export type ApprovalInterruptPayload = Readonly<{
  kind: "approval_required";
  schema_version: 1;
  actions: readonly ApprovalAction[];
}>;
export type ApprovalInterrupt = Readonly<{
  interruptId: string;
  payload: ApprovalInterruptPayload;
}>;
export type ApprovalInterruptResponse = {
  interrupt_id: string;
  decisions: { tool_call_id: string; option_id: ApprovalOptionId }[];
};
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
    !keys(value, ["kind", "schema_version", "actions"]) ||
    value.kind !== "approval_required" ||
    value.schema_version !== 1 ||
    !Array.isArray(value.actions) ||
    value.actions.length < 1 ||
    value.actions.length > 16 ||
    !value.actions.every(action) ||
    new Set(value.actions.map((item) => item.tool_call_id)).size !==
      value.actions.length
  ) {
    return { status: "invalid" };
  }
  return {
    status: "valid",
    interrupt: {
      interruptId: interrupt.id,
      payload: {
        kind: "approval_required",
        schema_version: 1,
        actions: value.actions,
      },
    },
  };
}

export function buildApprovalResponse(
  interrupt: ApprovalInterrupt,
  selections: ReadonlyMap<string, ApprovalOptionId>,
): ApprovalInterruptResponse {
  if (selections.size !== interrupt.payload.actions.length)
    throw new Error("审批选择不完整");
  const decisions = interrupt.payload.actions.map((item) => {
    const optionId = selections.get(item.tool_call_id);
    if (!optionId || !item.allowed_options.includes(optionId))
      throw new Error("审批选择无效");
    return { tool_call_id: item.tool_call_id, option_id: optionId };
  });
  return { interrupt_id: interrupt.interruptId, decisions };
}
