import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi, beforeEach } from "vitest";

import { TitleBar } from "@/components/layouts/title-bar";
import { getCurrentWindow } from "@tauri-apps/api/window";

vi.mock("@tauri-apps/api/window", () => ({
  getCurrentWindow: vi.fn(),
}));

describe("TitleBar Component", () => {
  const mockMinimize = vi.fn();
  const mockToggleMaximize = vi.fn();
  const mockClose = vi.fn();
  const mockIsMaximized = vi.fn().mockResolvedValue(false);
  const mockOnResized = vi.fn().mockResolvedValue(() => {});

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getCurrentWindow).mockReturnValue({
      minimize: mockMinimize,
      toggleMaximize: mockToggleMaximize,
      close: mockClose,
      isMaximized: mockIsMaximized,
      onResized: mockOnResized,
    } as unknown as ReturnType<typeof getCurrentWindow>);
  });

  test("renders the title bar and preserves window controls", async () => {
    const user = userEvent.setup();

    render(<TitleBar title="OpenDesign" />);

    expect(screen.getByRole("banner", { name: "窗口标题栏" })).toHaveAttribute(
      "data-tauri-drag-region",
    );

    await user.click(screen.getByRole("button", { name: "最小化" }));
    await user.click(screen.getByRole("button", { name: "最大化" }));
    await user.click(screen.getByRole("button", { name: "关闭" }));

    expect(mockMinimize).toHaveBeenCalledTimes(1);
    expect(mockToggleMaximize).toHaveBeenCalledTimes(1);
    expect(mockClose).toHaveBeenCalledTimes(1);
  });
});
