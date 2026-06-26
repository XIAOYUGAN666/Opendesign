import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

    await openApprovalModeMenu();
    await user.click(screen.getByRole("menuitem", { name: "替我审批" }));

    expect(getApprovalModeSnapshot()).toBe("auto_approve");
  });

  it("keeps the menu usable after mouse press is released", async () => {
    const user = userEvent.setup();
    render(<ApprovalModeSelector />);

    const trigger = screen.getByRole("button", { name: "审批模式：请求批准" });
    await openApprovalModeMenu();
    expect(screen.getByRole("menuitem", { name: "替我审批" })).toBeInTheDocument();
    fireEvent.mouseUp(trigger);

    await user.click(screen.getByRole("menuitem", { name: "替我审批" }));

    expect(getApprovalModeSnapshot()).toBe("auto_approve");
  });
});

async function openApprovalModeMenu() {
  const trigger = screen.getByRole("button", { name: "审批模式：请求批准" });
  fireEvent.pointerDown(trigger, { pointerType: "mouse" });
  fireEvent.mouseDown(trigger, { button: 0 });
  await waitFor(() => {
    expect(screen.getByRole("menuitem", { name: "替我审批" })).toBeInTheDocument();
  });
}
