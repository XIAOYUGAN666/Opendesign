import { act, render, screen } from "@testing-library/react";

import { AssistantLoadingState } from "@/components/assistant-ui/elements/loading-state.aui";

describe("AssistantLoadingState", () => {
  beforeEach(() => {
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it("renders the rounded loader at the assistant message position", () => {
    const { unmount } = render(<AssistantLoadingState />);

    const loader = screen.getByRole("status", { name: "AI 正在生成" });
    expect(loader).toHaveAttribute("data-slot", "generation-loader");
    expect(loader).toHaveClass("items-start");
    expect(screen.getByText("生成中")).toBeInTheDocument();

    const cells = loader.querySelectorAll('[aria-hidden="true"] > span');
    expect(cells).toHaveLength(9);
    expect(cells[0]).toHaveClass("rounded-[3px]");

    expect(cells[1]).toHaveClass("opacity-90");
    act(() => {
      jest.advanceTimersByTime(360);
    });
    expect(cells[1]).toHaveClass("opacity-15");

    unmount();
    expect(jest.getTimerCount()).toBe(0);
  });
});
