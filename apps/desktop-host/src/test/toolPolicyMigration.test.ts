import { describe, expect, it } from "vitest";
import {
  policyForVisibleTool,
  toolShouldBeVisible,
} from "@/assistant/approval/toolPolicyMigration";

describe("tool policy migration", () => {
  it("maps a legacy disabled tool to block", () => {
    expect(
      policyForVisibleTool({
        enabled: false,
        annotations: { readOnlyHint: true },
      }),
    ).toBe("block");
  });

  it("maps a legacy enabled read-only tool to always allow", () => {
    expect(
      policyForVisibleTool({
        enabled: true,
        annotations: { readOnlyHint: true },
      }),
    ).toBe("always_allow");
  });

  it("maps every other legacy enabled tool to ask", () => {
    expect(
      policyForVisibleTool({
        enabled: true,
        annotations: { readOnlyHint: false },
      }),
    ).toBe("ask");
    expect(
      policyForVisibleTool({ enabled: true, annotations: {} }),
    ).toBe("ask");
  });

  it("keeps blocked tools hidden and every other policy visible", () => {
    expect(toolShouldBeVisible("block")).toBe(false);
    expect(toolShouldBeVisible("ask")).toBe(true);
    expect(toolShouldBeVisible("always_allow")).toBe(true);
  });
});
