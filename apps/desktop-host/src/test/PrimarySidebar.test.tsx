import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppNavigationProvider } from "../navigation/AppNavigation";
import { PrimarySidebar } from "../shell/PrimarySidebar";

const switchToThread = vi.fn();
const openSettings = vi.fn();

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@assistant-ui/react")>();
  return {
    ...actual,
    useAui: () => ({
      threads: () => ({ switchToThread }),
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
    switchToThread.mockReset();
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

    const navigation = screen.getByRole("navigation", { name: "主导航" });
    expect(navigation).toBeInTheDocument();
    expect(navigation).toHaveClass("h-full", "min-h-0", "overflow-hidden");
    const primaryActions = within(navigation).getAllByRole("button").slice(0, 3);
    expect(primaryActions.map((button) => button.textContent?.trim())).toEqual([
      "新建任务",
      "连接器",
      "历史记录",
    ]);
    expect(screen.getByRole("button", { name: "新建任务" })).toHaveClass(
      "grid-cols-[1.25rem_minmax(0,1fr)_auto]",
    );
    expect(screen.getByRole("button", { name: "连接器" })).toHaveClass(
      "grid-cols-[1.25rem_minmax(0,1fr)_auto]",
    );
    expect(screen.getByRole("button", { name: "历史记录" })).toHaveClass(
      "grid-cols-[1.25rem_minmax(0,1fr)_auto]",
    );
    expect(
      screen.getByRole("button", { name: "新建任务" }).querySelector(".lucide-plus"),
    ).toHaveClass("size-3.5");
    expect(
      screen.getByRole("button", { name: "新建任务" }).querySelector(".lucide-plus")
        ?.parentElement,
    ).toHaveClass(
      "size-5",
      "rounded-full",
      "bg-muted/80",
      "text-foreground",
      "shadow-sm",
      "ring-1",
    );
    expect(
      screen.getByRole("button", { name: "新建任务" }).querySelector(".lucide-plus")
        ?.parentElement,
    ).not.toHaveClass("bg-foreground", "text-background");
    expect(
      screen.getByRole("button", { name: "连接器" }).querySelector(".lucide-orbit"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "历史记录" }).querySelector(
        ".lucide-history",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "用户资料" })).not.toBeInTheDocument();
    const settingsButton = screen.getByRole("button", { name: "设置" });
    const historyContent = navigation.querySelector(
      '[data-slot="collapsible-content"]',
    );
    expect(historyContent).toHaveClass("min-h-0", "flex-1", "overflow-y-auto");
    expect(settingsButton.parentElement).toHaveClass("shrink-0");
    expect(settingsButton.parentElement?.parentElement).toBe(navigation);
    expect(settingsButton).toHaveAttribute("aria-expanded", "false");
    await user.click(settingsButton);
    expect(openSettings).toHaveBeenCalledOnce();
    expect(screen.getByText("Mock thread")).toBeInTheDocument();

    const history = screen.getByRole("button", { name: "历史记录" });
    expect(history).toHaveAttribute("aria-expanded", "true");
    await user.click(history);
    expect(history).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Mock thread")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "新建任务" }));
    expect(switchToThread).toHaveBeenCalledWith(
      expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i,
      ),
    );
  });
});
