import { describe, expect, it } from "vitest";
import { projectApprovalToolStatus } from "@/assistant/approval/approvalToolStatus";
import type { ApprovalEvaluation, HumanApprovalResolution } from "@/assistant/approval/types";

const evaluation = (
  overrides: Partial<ApprovalEvaluation> = {},
): ApprovalEvaluation => ({
  tool_call_id: "call-1",
  connector_instance_id: "rfem-1",
  tool_name: "run_rfem_script",
  adapter_tool_name: "adapter_run",
  mode: "auto",
  outcome: "auto_allow",
  source: "reviewer",
  risk: "write",
  risk_codes: [],
  reason: "Reviewer allowed this call.",
  reserved_action: false,
  ...overrides,
});

const status = (overrides: Parameters<typeof projectApprovalToolStatus>[0] = {}) =>
  projectApprovalToolStatus({
    toolCallId: "call-1",
    toolName: "adapter_run",
    rawStatus: { type: "complete" },
    isError: false,
    evaluations: [],
    resolutions: [],
    ...overrides,
  });

describe("projectApprovalToolStatus", () => {
  it("keeps automatic approval separate from execution state", () => {
    expect(status({ evaluations: [evaluation()], rawStatus: { type: "running" } })).toMatchObject({
      approvalSummary: "Auto approved · run_rfem_script",
      execution: "running",
    });
    expect(status({ evaluations: [evaluation()], isError: true })).toMatchObject({
      approvalSummary: "Auto approved · run_rfem_script",
      execution: "failed",
    });
    expect(status({ evaluations: [evaluation({ mode: "skip" })] })).toMatchObject({
      approvalSummary: "Skip allowed · run_rfem_script",
      execution: "succeeded",
    });
  });

  it("does not mistake blocked or pending calls for successful executions", () => {
    expect(status({
      evaluations: [evaluation({ outcome: "blocked", reason: "scope mismatch" })],
      rawStatus: { type: "requires-action", reason: "interrupt" },
    })).toMatchObject({
      approvalSummary: "Auto blocked · scope mismatch",
      execution: "blocked",
      executionLabel: "Blocked · Not executed",
    });
    const pending = status({
      evaluations: [evaluation({ outcome: "human_required", mode: "manual" })],
      rawStatus: { type: "requires-action", reason: "interrupt" },
    });
    expect(pending.execution).toBe("waiting_approval");
    expect(pending.approvalSummary).toBeUndefined();
  });

  it("uses the exact resolution to distinguish denial from a failed approved run", () => {
    const reject: HumanApprovalResolution = { tool_call_id: "call-1", decision: "reject" };
    const approve: HumanApprovalResolution = { tool_call_id: "call-1", decision: "approve" };
    const human = evaluation({ outcome: "human_required", mode: "manual" });

    expect(status({ evaluations: [human], resolutions: [reject], isError: true })).toMatchObject({
      approvalSummary: "Denied · Not executed",
      execution: "denied",
    });
    expect(status({ evaluations: [human], resolutions: [approve], isError: true })).toMatchObject({
      approvalSummary: "User approved · run_rfem_script",
      execution: "failed",
    });
  });

  it("retains cancelled and interrupted states and never invents approval for duplicate facts", () => {
    expect(status({ rawStatus: { type: "incomplete", reason: "cancelled" } })).toMatchObject({ execution: "cancelled" });
    expect(status({ rawStatus: { type: "incomplete", reason: "error" } })).toMatchObject({ execution: "interrupted" });
    const duplicate = status({ evaluations: [evaluation(), evaluation({ reason: "duplicate" })] });
    expect(duplicate.execution).toBe("neutral");
    expect(duplicate.approvalSummary).toBeUndefined();
  });
});
