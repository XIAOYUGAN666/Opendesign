import {
  buildApprovalResponse,
  parseApprovalInterrupt,
} from "@/lib/agent-server/approval-contract";

const action = {
  tool_call_id: "call-1",
  action_hash: "a".repeat(64),
  display: { title: "执行命令", summary: "离线工作区", detail: null },
  reason: "需要确认",
  allowed_options: ["deny", "once"],
  grant_descriptor: null,
};
const value = {
  kind: "approval_required",
  schema_version: 1,
  actions: [action],
};

it("builds only ordered decision fields from a valid current interrupt", () => {
  const parsed = parseApprovalInterrupt({ id: "current", value });
  expect(parsed.status).toBe("valid");
  if (parsed.status !== "valid") throw new Error("expected valid interrupt");
  expect(
    buildApprovalResponse(parsed.interrupt, new Map([["call-1", "once"]])),
  ).toEqual({
    interrupt_id: "current",
    decisions: [{ tool_call_id: "call-1", option_id: "once" }],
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
  { ...value, project_id: "forged" },
  { ...value, actions: [] },
  { ...value, actions: [action, action] },
  { ...value, actions: [{ ...action, action_hash: "A".repeat(64) }] },
  { ...value, actions: [{ ...action, reason: "secret\ntext" }] },
  { ...value, actions: [{ ...action, allowed_options: ["once"] }] },
  { ...value, actions: [{ ...action, allowed_options: ["deny", "deny"] }] },
  { ...value, actions: [{ ...action, allowed_options: ["deny", "thread"] }] },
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
  expect(
    parseApprovalInterrupt({
      id: "current",
      value: {
        ...value,
        actions: [
          {
            ...action,
            allowed_options: ["deny", "once", "thread"],
            grant_descriptor: {
              descriptor_hash: "b".repeat(64),
              display: "相同操作",
            },
          },
        ],
      },
    }).status,
  ).toBe("valid");
});
