import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { ApprovalModeSelector } from "@/assistant/ApprovalModeSelector";
import { getApprovalModeSnapshot } from "@/assistant/approvalMode";

describe("ApprovalModeSelector", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("defaults to request approval and globally saves changes", async () => {
    const user = userEvent.setup();
    render(<ApprovalModeSelector />);

    expect(
      screen.getByRole("button", { name: "审批模式：请求批准" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "审批模式：请求批准" }));
    await user.click(screen.getByRole("menuitem", { name: "替我审批" }));

    expect(getApprovalModeSnapshot()).toBe("auto_approve");
  });
});
