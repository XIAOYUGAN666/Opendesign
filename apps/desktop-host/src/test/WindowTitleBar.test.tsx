import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppNavigationProvider } from "../navigation/AppNavigation";
import { WindowTitleBar } from "../shell/WindowTitleBar";

const tauriWindow = vi.hoisted(() => {
  const mockWindow = {
    minimize: vi.fn(),
    toggleMaximize: vi.fn(),
    close: vi.fn(),
    startDragging: vi.fn(),
  };

  return {
    getCurrentWindow: vi.fn(() => mockWindow),
    mockWindow,
  };
});

vi.mock("@tauri-apps/api/window", () => ({
  getCurrentWindow: tauriWindow.getCurrentWindow,
}));

describe("WindowTitleBar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tauriWindow.getCurrentWindow.mockReturnValue(tauriWindow.mockWindow);
  });

  it("renders app navigation controls before Windows controls", async () => {
    const user = userEvent.setup();
    render(
      <AppNavigationProvider>
        <WindowTitleBar />
      </AppNavigationProvider>,
    );

    expect(
      screen.getAllByRole("button").map((button) => button.getAttribute("aria-label")),
    ).toEqual(["折叠侧栏", "后退", "前进", "最小化", "最大化或还原", "关闭"]);
    expect(screen.getByRole("button", { name: "后退" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "前进" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "最小化" }));
    await user.click(screen.getByRole("button", { name: "最大化或还原" }));
    await user.click(screen.getByRole("button", { name: "关闭" }));

    expect(tauriWindow.mockWindow.minimize).toHaveBeenCalledOnce();
    expect(tauriWindow.mockWindow.toggleMaximize).toHaveBeenCalledOnce();
    expect(tauriWindow.mockWindow.close).toHaveBeenCalledOnce();
  });

  it("renders in a browser dev server without Tauri window metadata", () => {
    tauriWindow.getCurrentWindow.mockImplementation(() => {
      throw new TypeError("Cannot read properties of undefined (reading 'metadata')");
    });

    render(
      <AppNavigationProvider>
        <WindowTitleBar />
      </AppNavigationProvider>,
    );

    expect(screen.getByRole("button", { name: "最小化" })).toBeInTheDocument();
  });

  it("uses Codex-style panel icons for the sidebar state", async () => {
    const user = userEvent.setup();
    render(
      <AppNavigationProvider>
        <WindowTitleBar />
      </AppNavigationProvider>,
    );

    const collapseButton = screen.getByRole("button", { name: "折叠侧栏" });
    expect(collapseButton.querySelector(".lucide-panel-left")).toBeInTheDocument();
    expect(collapseButton).toHaveClass("duration-150", "ease-out");

    await user.click(collapseButton);

    const expandButton = screen.getByRole("button", { name: "展开侧栏" });
    expect(expandButton.querySelector(".lucide-panel-right")).toBeInTheDocument();
  });
});
