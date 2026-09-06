import { fireEvent, render, screen } from "@testing-library/react";

import {
  ReasoningContent,
  ReasoningRoot,
  ReasoningText,
  ReasoningTrigger,
} from "@/components/assistant-ui/elements/reasoning";

function ReasoningFixture({
  active = false,
  streaming = false,
}: {
  active?: boolean;
  streaming?: boolean;
}) {
  return (
    <ReasoningRoot streaming={streaming}>
      <ReasoningTrigger active={active} />
      <ReasoningContent>
        <ReasoningText>Checking the model.</ReasoningText>
      </ReasoningContent>
    </ReasoningRoot>
  );
}

describe("ReasoningRoot", () => {
  it("shows a shimmer on the reasoning label while active", () => {
    const view = render(<ReasoningFixture active />);

    expect(
      view.container.querySelector('[data-slot="reasoning-trigger-label"]'),
    ).toHaveClass("shimmer");
  });

  it("uses the borderless ghost surface by default", () => {
    const view = render(<ReasoningFixture />);
    const root = view.container.querySelector('[data-slot="reasoning-root"]');

    if (!root) throw new Error("Reasoning root was not rendered");

    expect(root).toHaveAttribute("data-variant", "ghost");
    expect(root).not.toHaveClass("border");
  });

  it("opens while a stream is running even if the reader had collapsed it", () => {
    const view = render(<ReasoningFixture />);
    const root = view.container.querySelector('[data-slot="reasoning-root"]');

    if (!root) throw new Error("Reasoning root was not rendered");

    fireEvent.click(screen.getByRole("button", { name: "Reasoning" }));
    fireEvent.click(screen.getByRole("button", { name: "Reasoning" }));
    expect(root).toHaveAttribute("data-closed");

    view.rerender(<ReasoningFixture streaming />);
    expect(root).toHaveAttribute("data-open");
  });

  it("automatically collapses after a stream settles, even if the reader had opened it", () => {
    const view = render(<ReasoningFixture />);
    const root = view.container.querySelector('[data-slot="reasoning-root"]');

    if (!root) throw new Error("Reasoning root was not rendered");

    fireEvent.click(screen.getByRole("button", { name: "Reasoning" }));
    expect(root).toHaveAttribute("data-open");

    view.rerender(<ReasoningFixture streaming />);
    expect(root).toHaveAttribute("data-open");

    view.rerender(<ReasoningFixture />);
    expect(root).toHaveAttribute("data-closed");
  });
});
