import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppNavigationProvider } from "../navigation/AppNavigation";
import { PrimarySidebar } from "../shell/PrimarySidebar";

const switchToNewThread = vi.fn();
const openSettings = vi.fn();

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@assistant-ui/react")>();
  return {
    ...actual,
    useAui: () => ({
      threads: () => ({ switchToNewThread }),
    }),
  };
});

vi.mock("@/components/assistant-ui/thread-list", () => ({
  ThreadList: ({ onSelectThread }: { onSelectThread?: (threadId: string) => void }) => (
    <button type="button" onClick={() => onSelectThread?.("thread-1")}>
      Mock thread
    </button>
  ),
}));

describe("PrimarySidebar", () => {
  beforeEach(() => {
    switchToNewThread.mockReset();
    openSettings.mockReset();
  });

  it("renders primary actions, collapsible history, and the fixed settings entry", async () => {
    const user = userEvent.setup();
    render(
      <AppNavigationProvider>
        <PrimarySidebar
          settingsOpen={false}
          onOpenSettings={openSettings}
          settingsButtonRef={{ current: null }}
        />
      </AppNavigationProvider>,
    );

    expect(screen.getByRole("navigation", { name: "主导航" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New chat" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "插件" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "用户资料" })).not.toBeInTheDocument();
    const settingsButton = screen.getByRole("button", { name: "设置" });
    expect(settingsButton).toHaveAttribute("aria-expanded", "false");
    await user.click(settingsButton);
    expect(openSettings).toHaveBeenCalledOnce();
    expect(screen.getByText("Mock thread")).toBeInTheDocument();

    const history = screen.getByRole("button", { name: "历史记录" });
    expect(history).toHaveAttribute("aria-expanded", "true");
    await user.click(history);
    expect(history).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Mock thread")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "New chat" }));
    expect(switchToNewThread).toHaveBeenCalledOnce();
  });
});
