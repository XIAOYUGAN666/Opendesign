import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AppNavigationProvider } from "../navigation/AppNavigation";
import { WindowTitleBar } from "../shell/WindowTitleBar";

const mockWindow = {
  minimize: vi.fn(),
  toggleMaximize: vi.fn(),
  close: vi.fn(),
  startDragging: vi.fn(),
};

vi.mock("@tauri-apps/api/window", () => ({
  getCurrentWindow: () => mockWindow,
}));

describe("WindowTitleBar", () => {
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

    expect(mockWindow.minimize).toHaveBeenCalledOnce();
    expect(mockWindow.toggleMaximize).toHaveBeenCalledOnce();
    expect(mockWindow.close).toHaveBeenCalledOnce();
  });
});
