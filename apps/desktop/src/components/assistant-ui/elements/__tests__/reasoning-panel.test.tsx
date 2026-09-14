import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";

import {
  ReasoningPanel,
  type ReasoningStep,
} from "@/components/assistant-ui/elements/reasoning-panel";

const steps: ReasoningStep[] = [
  { title: "检查输入", body: "先确认约束。" },
  { title: "整理结果", body: "再输出结论。" },
];

function ControlledPanel({
  initialOpen = false,
  streaming = false,
  visibleSteps = steps.length,
}: {
  initialOpen?: boolean;
  streaming?: boolean;
  visibleSteps?: number;
}) {
  const [open, setOpen] = useState(initialOpen);

  return (
    <ReasoningPanel
      steps={steps}
      visibleSteps={visibleSteps}
      streaming={streaming}
      open={open}
      onOpenChange={setOpen}
      restingLabel="Done thinking"
    />
  );
}

describe("ReasoningPanel", () => {
  beforeAll(() => {
    (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT =
      true;
  });

  it("renders the official panel slot and only the visible ordered steps", () => {
    const view = render(
      <ControlledPanel initialOpen visibleSteps={1} />,
    );

    expect(
      view.container.querySelector('[data-slot="reasoning-panel"]'),
    ).toBeInTheDocument();
    expect(screen.getByText("检查输入")).toBeInTheDocument();
    expect(screen.getByText("先确认约束。")).toBeInTheDocument();
    expect(screen.queryByText("整理结果")).not.toBeInTheDocument();
  });

  it("supports keyboard toggling and exposes the disclosure state", async () => {
    const user = userEvent.setup();
    render(<ControlledPanel />);

    const trigger = screen.getByRole("button", { name: "Done thinking" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    trigger.focus();
    await user.keyboard("{Enter}");

    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("整理结果")).toBeInTheDocument();
  });

  it("marks the latest step as active while streaming", () => {
    const view = render(<ControlledPanel initialOpen streaming />);
    const rows = view.container.querySelectorAll("li");

    expect(rows).toHaveLength(2);
    expect(rows[0]?.querySelector("[aria-hidden]")).not.toHaveClass(
      "animate-pulse",
    );
    expect(rows[1]?.querySelector("[aria-hidden]")).toHaveClass(
      "animate-pulse",
    );
  });

  it("reports pointer disclosure changes through the controlled callback", () => {
    const onOpenChange = jest.fn();
    render(
      <ReasoningPanel
        steps={steps}
        visibleSteps={steps.length}
        streaming={false}
        open={false}
        onOpenChange={onOpenChange}
        restingLabel="Done thinking"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Done thinking" }));

    expect(onOpenChange).toHaveBeenCalledWith(
      true,
      expect.objectContaining({ reason: "trigger-press" }),
    );
  });
});
