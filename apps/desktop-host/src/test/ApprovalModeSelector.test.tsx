import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApprovalModeSelectorView } from "@/assistant/approval/ApprovalModeSelector";

describe("ApprovalModeSelector", () => {
  it("lists Manual, Auto, Skip in the Claude-aligned order", async () => {
    const user = userEvent.setup();
    const onModeChange = vi.fn();
    render(
      <ApprovalModeSelectorView
        autoDegraded={false}
        mode="auto"
        onModeChange={onModeChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: "审批模式：Auto" }));

    expect((await screen.findAllByRole("menuitem")).map((item) => item.textContent)).toEqual([
      "ManualAsk before tools that are not already allowed.",
      "AutoReview tool calls automatically and ask when needed.",
      "SkipSkip ordinary approval checks for this task.",
    ]);
    await user.click(screen.getByRole("menuitem", { name: /Skip/ }));
    expect(onModeChange).toHaveBeenCalledWith("skip");
  });

  it("keeps the selected Auto value while exposing temporary degradation", () => {
    render(
      <ApprovalModeSelectorView
        autoDegraded
        mode="auto"
        onModeChange={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "审批模式：Auto · Approval required" }),
    ).toBeInTheDocument();
  });

  it("disables the trigger while a pending approval locks run-changing controls", () => {
    render(
      <ApprovalModeSelectorView
        autoDegraded={false}
        disabled
        mode="auto"
        onModeChange={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "审批模式：Auto" })).toBeDisabled();
  });
});
