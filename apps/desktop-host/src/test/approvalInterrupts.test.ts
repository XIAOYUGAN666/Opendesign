import { describe, expect, it } from "vitest";
import {
  buildResumeSubmission,
  projectApprovalInterrupts,
  type PendingToolCall,
} from "@/assistant/approval/approvalInterrupts";
import type { ApprovalEvaluation, TaskApprovalGrant } from "@/assistant/approval/types";

const evaluation = (
  toolCallId: string,
  adapterToolName: string,
  toolName = adapterToolName,
): ApprovalEvaluation => ({
  tool_call_id: toolCallId,
  connector_instance_id: "rfem-connector-1",
  tool_name: toolName,
  adapter_tool_name: adapterToolName,
  mode: "manual",
  outcome: "human_required",
  source: "reviewer",
  risk: "write",
  risk_codes: [],
  reason: "Requires confirmation.",
  reserved_action: false,
});

const toolCall = (
  id: string,
  name: string,
  args: Record<string, unknown>,
): PendingToolCall => ({ id, name, args });

describe("projectApprovalInterrupts", () => {
  it("preserves interrupt and action order while pairing snake-case HITL payloads", () => {
    const actions = projectApprovalInterrupts({
      interrupts: [
        {
          id: "interrupt-1",
          checkpointId: "checkpoint-1",
          value: {
            action_requests: [
              { name: "rfem_create", args: { model: "A" }, description: "Create model" },
              { name: "rfem_run", args: { case: 1 } },
            ],
            review_configs: [
              { action_name: "rfem_create", allowed_decisions: ["approve", "reject"] },
              { action_name: "rfem_run", allowed_decisions: ["approve", "reject"] },
            ],
          },
        },
      ],
      evaluations: [evaluation("call-1", "rfem_create", "create_model"), evaluation("call-2", "rfem_run")],
      toolCalls: [
        toolCall("call-1", "rfem_create", { model: "A" }),
        toolCall("call-2", "rfem_run", { case: 1 }),
      ],
    });

    expect(actions.errors).toEqual([]);
    expect(actions.actions.map((action) => action.id)).toEqual([
      "checkpoint-1:interrupt-1:0",
      "checkpoint-1:interrupt-1:1",
    ]);
    expect(actions.actions.map((action) => action.evaluation.tool_call_id)).toEqual([
      "call-1",
      "call-2",
    ]);
    expect(actions.actions[0]).toMatchObject({
      toolName: "create_model",
      description: "Create model",
    });
  });

  it("accepts camel-case payloads and rejects malformed or unsafe pairings", () => {
    const valid = projectApprovalInterrupts({
      interrupts: [
        {
          id: "interrupt-1",
          value: {
            actionRequests: [{ name: "rfem_run", args: { case: 1 } }],
            reviewConfigs: [
              { actionName: "rfem_run", allowedDecisions: ["approve", "reject"] },
            ],
          },
        },
      ],
      evaluations: [evaluation("call-1", "rfem_run")],
      toolCalls: [toolCall("call-1", "rfem_run", { case: 1 })],
    });
    expect(valid.actions).toHaveLength(1);

    const missingEvaluation = projectApprovalInterrupts({
      interrupts: [
        {
          id: "interrupt-1",
          value: {
            action_requests: [{ name: "rfem_run", args: { case: 1 } }],
            review_configs: [
              { action_name: "rfem_run", allowed_decisions: ["approve", "reject"] },
            ],
          },
        },
      ],
      evaluations: [],
      toolCalls: [],
    });
    expect(missingEvaluation.actions).toEqual([]);
    expect(missingEvaluation.errors[0]?.message).toMatch(/匹配/);
  });
});

describe("buildResumeSubmission", () => {
  const existing: readonly TaskApprovalGrant[] = [
    { connector_instance_id: "ci_existing", tool_name: "health_check" },
  ];

  it("creates one complete command and atomically merges exact task grants", () => {
    const result = buildResumeSubmission(
      [
        {
          interruptId: "i-1",
          decisions: [{ type: "approve" }, { type: "reject" }],
        },
        { interruptId: "i-2", decisions: [{ type: "approve" }] },
      ],
      existing,
      [
        { connector_instance_id: "ci_existing", tool_name: "health_check" },
        { connector_instance_id: "ci_test", tool_name: "run_rfem_script" },
      ],
    );

    expect(result).toEqual({
      command: {
        resume: {
          "i-1": { decisions: [{ type: "approve" }, { type: "reject" }] },
          "i-2": { decisions: [{ type: "approve" }] },
        },
        update: {
          task_approval_grants: [
            { connector_instance_id: "ci_existing", tool_name: "health_check" },
            { connector_instance_id: "ci_test", tool_name: "run_rfem_script" },
          ],
        },
      },
      multitaskStrategy: "reject",
    });
    expect(existing).toEqual([
      { connector_instance_id: "ci_existing", tool_name: "health_check" },
    ]);
  });

  it("rejects partial, empty, and non-approval decision lists", () => {
    expect(() =>
      buildResumeSubmission([{ interruptId: "i-1", decisions: [] }], [], []),
    ).toThrow(/empty/i);
    expect(() =>
      buildResumeSubmission(
        [{ interruptId: "i-1", decisions: [{ type: "edit" } as never] }],
        [],
        [],
      ),
    ).toThrow(/approve or reject/i);
    expect(() => buildResumeSubmission([], [], [])).toThrow(/at least one/i);
  });
});
