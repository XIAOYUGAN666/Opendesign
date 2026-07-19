import { createRef } from "react";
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

const toggleStatusPanel = vi.fn();

function renderTitleBar({
  available = true,
  open = false,
}: {
  available?: boolean;
  open?: boolean;
} = {}) {
  const buttonRef = createRef<HTMLButtonElement>();
  const view = render(
    <AppNavigationProvider>
      <WindowTitleBar
        statusPanelAvailable={available}
        statusPanelOpen={open}
        statusPanelId="run-status-panel"
        onToggleStatusPanel={toggleStatusPanel}
        statusPanelButtonRef={buttonRef}
      />
    </AppNavigationProvider>,
  );
  return { ...view, buttonRef };
}

describe("WindowTitleBar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    toggleStatusPanel.mockClear();
    tauriWindow.getCurrentWindow.mockReturnValue(tauriWindow.mockWindow);
  });

  it("renders app navigation controls before Windows controls", async () => {
    const user = userEvent.setup();
    renderTitleBar();

    expect(
      screen.getAllByRole("button").map((button) => button.getAttribute("aria-label")),
    ).toEqual([
      "折叠侧栏",
      "后退",
      "前进",
      "展开任务状态栏",
      "最小化",
      "最大化或还原",
      "关闭",
    ]);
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

    renderTitleBar();

    expect(screen.getByRole("button", { name: "最小化" })).toBeInTheDocument();
  });

  it("uses Codex-style panel icons for the sidebar state", async () => {
    const user = userEvent.setup();
    renderTitleBar();

    const collapseButton = screen.getByRole("button", { name: "折叠侧栏" });
    expect(collapseButton.querySelector(".lucide-panel-left")).toBeInTheDocument();
    expect(collapseButton).toHaveClass("duration-150", "ease-out");

    await user.click(collapseButton);

    const expandButton = screen.getByRole("button", { name: "展开侧栏" });
    expect(expandButton.querySelector(".lucide-panel-right")).toBeInTheDocument();
  });

  it("exposes controlled status-panel semantics only when available", async () => {
    const user = userEvent.setup();
    const { rerender, buttonRef } = renderTitleBar();
    const expand = screen.getByRole("button", { name: "展开任务状态栏" });
    expect(expand).toHaveAttribute("aria-controls", "run-status-panel");
    expect(expand).toHaveAttribute("aria-expanded", "false");
    expect(buttonRef.current).toBe(expand);

    await user.click(expand);
    expect(toggleStatusPanel).toHaveBeenCalledOnce();

    rerender(
      <AppNavigationProvider>
        <WindowTitleBar
          statusPanelAvailable
          statusPanelOpen
          statusPanelId="run-status-panel"
          onToggleStatusPanel={toggleStatusPanel}
          statusPanelButtonRef={buttonRef}
        />
      </AppNavigationProvider>,
    );
    expect(screen.getByRole("button", { name: "折叠任务状态栏" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );

    rerender(
      <AppNavigationProvider>
        <WindowTitleBar
          statusPanelAvailable={false}
          statusPanelOpen
          statusPanelId="run-status-panel"
          onToggleStatusPanel={toggleStatusPanel}
          statusPanelButtonRef={buttonRef}
        />
      </AppNavigationProvider>,
    );
    expect(screen.queryByRole("button", { name: /任务状态栏/ })).not.toBeInTheDocument();
  });
});
