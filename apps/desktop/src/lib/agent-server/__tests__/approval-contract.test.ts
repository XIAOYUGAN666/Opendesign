import {
  buildApprovalResponse,
  parseApprovalInterrupt,
} from "@/lib/agent-server/approval-contract";

const action = {
  tool_call_id: "call-1",
  action_hash: "a".repeat(64),
  display: { title: "执行命令", summary: "离线项目", detail: null },
  reason: "需要确认",
  allowed_options: ["deny", "once"],
  grant_descriptor: null,
};
const payload = (actions = [action]) =>
  ({
    actionRequests: actions.map((args) => ({ name: "execute", args })),
    reviewConfigs: actions.map(() => ({
      action_name: "execute",
      allowedDecisions: ["approve", "reject"],
    })),
  }) as Record<string, unknown>;
const value = payload();

it("builds only ordered decision fields from a valid current interrupt", () => {
  const parsed = parseApprovalInterrupt({ id: "current", value });
  expect(parsed.status).toBe("valid");
  if (parsed.status !== "valid") throw new Error("expected valid interrupt");
  expect(
    buildApprovalResponse(parsed.interrupt, new Map([["call-1", "once"]])),
  ).toEqual({
    decisions: [{ type: "approve" }],
  });
  expect(() =>
    buildApprovalResponse(parsed.interrupt, new Map([["call-1", "thread"]])),
  ).toThrow();
  expect(() => buildApprovalResponse(parsed.interrupt, new Map())).toThrow();
});

it.each([
  { ...value, schema_version: "1" },
  { ...value, schema_version: 2 },
  { ...value, kind: "automatic_review" },
  { ...value, workspace_id: "forged" },
  payload([]),
  payload([action, action]),
  payload([{ ...action, action_hash: "A".repeat(64) }]),
  payload([{ ...action, reason: "secret\ntext" }]),
  payload([{ ...action, allowed_options: ["once"] }]),
  payload([{ ...action, allowed_options: ["deny", "deny"] }]),
  payload([{ ...action, allowed_options: ["deny", "thread"] }]),
  {
    ...value,
    actions: [
      {
        ...action,
        grant_descriptor: { descriptor_hash: "b".repeat(64), display: "scope" },
      },
    ],
  },
  {
    ...value,
    actions: [{ ...action, display: { ...action.display, command: "hidden" } }],
  },
])("rejects invalid public payload %#", (invalid) => {
  expect(parseApprovalInterrupt({ id: "current", value: invalid }).status).toBe(
    "invalid",
  );
});

it("accepts thread only with the declared safe descriptor", () => {
  const grantedAction = {
    ...action,
    allowed_options: ["deny", "once", "thread"],
    grant_descriptor: { descriptor_hash: "b".repeat(64), display: "相同操作" },
  };
  const parsed = parseApprovalInterrupt({
    id: "current",
    value: {
      actionRequests: [{ name: "execute", args: grantedAction }],
      reviewConfigs: [
        { action_name: "execute", allowedDecisions: ["approve", "reject"] },
      ],
    },
  });
  expect(parsed.status).toBe("valid");
  if (parsed.status !== "valid") throw new Error("invalid");
  expect(
    buildApprovalResponse(parsed.interrupt, new Map([["call-1", "thread"]])),
  ).toEqual({ decisions: [{ type: "approve" }], grant_requests: ["call-1"] });
});
