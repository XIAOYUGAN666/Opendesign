import { describe, expect, it } from "vitest";
import { buildApprovalDecision, buildRejectDecision } from "../assistant/interrupts/interruptPayload";

describe("interruptPayload", () => {
  it("builds approve decision payload", () => {
    expect(buildApprovalDecision("dlubal_rfem.run_calculation")).toEqual({
      decisions: [{ type: "approve", tool: "dlubal_rfem.run_calculation" }],
    });
  });

  it("builds reject decision payload", () => {
    expect(buildRejectDecision("dlubal_rfem.run_calculation")).toEqual({
      decisions: [{ type: "reject", tool: "dlubal_rfem.run_calculation" }],
    });
  });
});
