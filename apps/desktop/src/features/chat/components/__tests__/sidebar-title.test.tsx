import { act, fireEvent, render, screen } from "@testing-library/react";
import { SidebarTitle } from "@/features/chat/components/sidebar-title";

describe("sidebar title reading", () => {
  let finish: (() => void) | null;
  const cancel = jest.fn();
  const animate = jest.fn(() => ({
    cancel,
    set onfinish(callback: () => void) {
      finish = callback;
    },
  }));

  beforeEach(() => {
    finish = null;
    jest.clearAllMocks();
    Object.defineProperty(HTMLElement.prototype, "clientWidth", {
      configurable: true,
      get: () => 100,
    });
    Object.defineProperty(HTMLElement.prototype, "scrollWidth", {
      configurable: true,
      get: () => 300,
    });
    HTMLElement.prototype.animate =
      animate as unknown as typeof HTMLElement.prototype.animate;
    window.matchMedia = jest.fn().mockReturnValue({
      matches: false,
      addEventListener: jest.fn(),
      removeEventListener: jest.fn(),
    });
  });

  it("reads once, holds the end, and resets when leaving the row", () => {
    render(
      <li data-sidebar="menu-item">
        <SidebarTitle>完整的长标题</SidebarTitle>
      </li>,
    );
    const text = screen.getByText("完整的长标题");
    const viewport = text.parentElement!;
    expect(viewport).toHaveAttribute("data-phase", "idle");
    fireEvent.pointerEnter(viewport);
    expect(viewport).toHaveAttribute("data-phase", "reading");
    expect(animate).toHaveBeenCalledTimes(1);
    act(() => finish?.());
    expect(viewport).toHaveAttribute("data-phase", "complete");
    fireEvent.pointerEnter(viewport);
    expect(animate).toHaveBeenCalledTimes(1);
    fireEvent.pointerLeave(viewport.closest("li")!);
    expect(viewport).toHaveAttribute("data-phase", "idle");
    expect(cancel).toHaveBeenCalled();
  });

  it("skips motion when reduced motion is requested", () => {
    window.matchMedia = jest.fn().mockReturnValue({
      matches: true,
      addEventListener: jest.fn(),
      removeEventListener: jest.fn(),
    });
    render(<SidebarTitle>完整的长标题</SidebarTitle>);
    const viewport = screen.getByText("完整的长标题").parentElement!;
    fireEvent.pointerEnter(viewport);
    expect(animate).not.toHaveBeenCalled();
    expect(viewport).toHaveAttribute("data-phase", "complete");
  });
});
