import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { RunStatusSection } from "@/assistant/runStatus/RunStatusSection";

describe("RunStatusSection", () => {
  it("uses a native controlled trigger and a height transition", async () => {
    const user = userEvent.setup();

    function Harness() {
      const [open, setOpen] = useState(true);
      return (
        <RunStatusSection title="任务进度" open={open} onOpenChange={setOpen}>
          <p>计划内容</p>
        </RunStatusSection>
      );
    }

    render(<Harness />);

    const trigger = screen.getByRole("button", { name: "任务进度" });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    const content = document.querySelector('[data-slot="collapsible-content"]');
    expect(content).toHaveClass(
      "h-[var(--collapsible-panel-height)]",
      "transition-[height]",
      "data-[starting-style]:h-0",
      "data-[ending-style]:h-0",
      "motion-reduce:transition-none",
    );

    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
  });
});
