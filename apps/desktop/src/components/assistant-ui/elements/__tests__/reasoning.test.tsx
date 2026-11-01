import { fireEvent, render, screen } from "@testing-library/react";

import {
  ReasoningContent,
  ReasoningRoot,
  ReasoningText,
  ReasoningTrigger,
  type ReasoningRootProps,
} from "@/components/assistant-ui/elements/reasoning";

function ReasoningFixture({
  active = false,
  streaming = false,
  variant,
}: {
  active?: boolean;
  streaming?: boolean;
  variant?: ReasoningRootProps["variant"];
}) {
  return (
    <ReasoningRoot streaming={streaming} variant={variant}>
      <ReasoningTrigger active={active} />
      <ReasoningContent>
        <ReasoningText>Checking the model.</ReasoningText>
      </ReasoningContent>
    </ReasoningRoot>
  );
}

describe("ReasoningRoot", () => {
  it("uses a borderless default and switches the Chinese label with real activity", () => {
    const view = render(<ReasoningFixture active streaming />);
    expect(view.container.querySelector('[data-slot="reasoning-root"]')).not.toHaveClass("border");
    expect(screen.getByRole("button", { name: "正在深度思考" })).toBeInTheDocument();
    view.rerender(<ReasoningFixture />);
    expect(screen.getByRole("button", { name: "已思考" })).toBeInTheDocument();
    expect(view.container.querySelector('[data-slot="reasoning-trigger-label"]')).not.toHaveClass("shimmer");
  });

  it("shows a shimmer on the reasoning label while active", () => {
    const view = render(<ReasoningFixture active />);

    expect(
      view.container.querySelector('[data-slot="reasoning-trigger-label"]'),
    ).toHaveClass("shimmer");
  });

  it("supports the official borderless ghost variant explicitly", () => {
    const view = render(<ReasoningFixture variant="ghost" />);
    const root = view.container.querySelector('[data-slot="reasoning-root"]');

    if (!root) throw new Error("Reasoning root was not rendered");

    expect(root).toHaveAttribute("data-variant", "ghost");
    expect(root).not.toHaveClass("border");
  });

  it("preserves the reader's collapsed choice while a stream is running", () => {
    const view = render(<ReasoningFixture />);
    const root = view.container.querySelector('[data-slot="reasoning-root"]');

    if (!root) throw new Error("Reasoning root was not rendered");

    fireEvent.click(screen.getByRole("button", { name: "已思考" }));
    fireEvent.click(screen.getByRole("button", { name: "已思考" }));
    expect(root).toHaveAttribute("data-closed");

    view.rerender(<ReasoningFixture streaming />);
    expect(root).toHaveAttribute("data-closed");
  });

  it("preserves the reader's expanded choice when a stream settles", () => {
    const view = render(<ReasoningFixture />);
    const root = view.container.querySelector('[data-slot="reasoning-root"]');

    if (!root) throw new Error("Reasoning root was not rendered");

    fireEvent.click(screen.getByRole("button", { name: "已思考" }));
    expect(root).toHaveAttribute("data-open");

    view.rerender(<ReasoningFixture streaming />);
    expect(root).toHaveAttribute("data-open");

    view.rerender(<ReasoningFixture />);
    expect(root).toHaveAttribute("data-open");
  });

  it("follows streaming until the reader makes an explicit choice", () => {
    const view = render(<ReasoningFixture />);
    const trigger = screen.getByRole("button", { name: "已思考" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    view.rerender(<ReasoningFixture streaming />);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    view.rerender(<ReasoningFixture />);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
  });
});
