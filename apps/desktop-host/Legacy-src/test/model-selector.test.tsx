import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ModelSelector } from "@/components/assistant-ui/model-selector";

Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
  configurable: true,
  value: vi.fn(),
  writable: true,
});

const MODELS = [
  {
    id: "alpha",
    name: "Alpha",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
  },
  { id: "beta", name: "Beta", efforts: true },
] as const;

function renderSelector() {
  return render(
    <ModelSelector.Root
      models={MODELS}
      defaultValue="alpha"
      defaultEffort="high"
      onValueChange={vi.fn()}
    >
      <ModelSelector.Trigger />
      <ModelSelector.Content searchable={false} />
    </ModelSelector.Root>,
  );
}

describe("ModelSelector registry component", () => {
  it("implements the official combobox/listbox focus contract", async () => {
    const user = userEvent.setup();
    renderSelector();

    const trigger = screen.getByRole("combobox");
    expect(trigger).toHaveAttribute("aria-haspopup", "listbox");

    trigger.focus();
    await user.keyboard("{ArrowDown}");

    const content = document.querySelector<HTMLElement>(
      '[data-slot="model-selector-content"]',
    );
    expect(content).toBeInTheDocument();
    if (!content) throw new Error("Model selector content did not open");

    expect(within(content).getByRole("listbox")).toBeInTheDocument();
    expect(
      content.querySelector('input[aria-label="Model"][readonly]'),
    ).toBeInTheDocument();
  });

  it("exposes reasoning effort as a keyboard-operable radiogroup", async () => {
    const user = userEvent.setup();
    renderSelector();
    await user.click(screen.getByRole("combobox"));

    const group = screen.getByRole("radiogroup", { name: "Thinking" });
    const high = within(group).getByRole("radio", { name: "High" });
    const max = within(group).getByRole("radio", { name: "Max" });

    expect(high).toHaveAttribute("data-checked");
    high.focus();
    await user.keyboard("{ArrowRight}");
    expect(max).toHaveAttribute("data-checked");
  });

  it("uses a pointer cursor for reasoning effort choices", async () => {
    const user = userEvent.setup();
    renderSelector();
    await user.click(screen.getByRole("combobox"));

    const group = screen.getByRole("radiogroup", { name: "Thinking" });
    expect(within(group).getByRole("radio", { name: "High" })).toHaveClass(
      "cursor-pointer",
    );
  });

  it("uses the shared hover treatment for model rows", async () => {
    const user = userEvent.setup();
    renderSelector();
    await user.click(screen.getByRole("combobox"));

    const alpha = screen.getByRole("option", { name: "Alpha" });
    expect(alpha).toHaveClass("transition-colors");
    expect(alpha).toHaveClass("hover:bg-muted");

    await user.hover(alpha);
    expect(alpha).toHaveClass("hover:text-foreground");
  });

  it("distinguishes the chosen model from cmdk navigation state", async () => {
    const user = userEvent.setup();
    renderSelector();
    await user.click(screen.getByRole("combobox"));

    const alpha = screen.getByRole("option", { name: "Alpha" });
    const beta = screen.getByRole("option", { name: "Beta" });

    expect(alpha).toHaveAttribute("data-current", "true");
    expect(alpha).toHaveClass("data-current:bg-muted");
    expect(beta).not.toHaveAttribute("data-current");
    expect(beta).toHaveClass("data-[selected=true]:bg-muted");
    expect(beta).not.toHaveClass("data-selected:bg-muted");
  });
});
