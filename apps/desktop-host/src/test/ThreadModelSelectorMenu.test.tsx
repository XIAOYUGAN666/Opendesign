import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ThreadModelSelectorMenu } from "@/assistant/ThreadModelSelectorMenu";

Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
  configurable: true,
  value: vi.fn(),
  writable: true,
});

function renderMenu() {
  const onEffortChange = vi.fn();
  const onValueChange = vi.fn();
  render(
    <ThreadModelSelectorMenu
      effort="high"
      onEffortChange={onEffortChange}
      onValueChange={onValueChange}
      value="deepseek:deepseek-v4-flash"
    />,
  );
  return { onEffortChange, onValueChange };
}

function openContent() {
  const content = document.querySelector<HTMLElement>(
    '[data-slot="model-selector-content"]',
  );
  if (!content) throw new Error("Model selector menu did not open");
  return content;
}

describe("ThreadModelSelectorMenu", () => {
  it("renders the approved default and only model logos and names", async () => {
    const user = userEvent.setup();
    renderMenu();

    const trigger = screen.getByRole("combobox");
    expect(trigger).toHaveClass("max-w-[min(14rem,100%)]");
    expect(trigger).toHaveTextContent("DeepSeek V4 Flash");
    expect(trigger).toHaveTextContent("High");
    expect(
      trigger.querySelector('[data-provider-logo="deepseek"]'),
    ).toBeInTheDocument();

    await user.click(trigger);
    const content = openContent();
    expect(
      within(content).getByPlaceholderText("Search models..."),
    ).toBeInTheDocument();
    expect(within(content).getAllByText("OpenAI")).toHaveLength(2);
    expect(within(content).getAllByText("DeepSeek")).toHaveLength(2);

    for (const subtitle of [
      "复杂工程任务",
      "通用快速模型",
      "低成本 smoke",
      "可选 provider smoke",
      "手动高能力验证",
    ]) {
      expect(within(content).queryByText(subtitle)).not.toBeInTheDocument();
    }
  });

  it("composes search with multi-provider filters", async () => {
    const user = userEvent.setup();
    renderMenu();
    await user.click(screen.getByRole("combobox"));
    const content = openContent();

    await user.click(within(content).getByRole("button", { name: "OpenAI" }));
    expect(within(content).getByText("GPT-5.4")).toBeInTheDocument();
    expect(
      within(content).queryByText("DeepSeek V4 Pro"),
    ).not.toBeInTheDocument();

    const search = within(content).getByPlaceholderText("Search models...");
    await user.type(search, "DeepSeek");
    expect(within(content).getByText("No models found.")).toBeInTheDocument();
  });

  it("returns the selected allowlist model id", async () => {
    const user = userEvent.setup();
    const { onValueChange } = renderMenu();
    await user.click(screen.getByRole("combobox"));
    const content = openContent();

    await user.click(within(content).getByText("GPT-5.4 Nano"));
    expect(onValueChange).toHaveBeenCalledWith(
      "openai:gpt-5.4-nano-2026-03-17",
    );
  });
});
