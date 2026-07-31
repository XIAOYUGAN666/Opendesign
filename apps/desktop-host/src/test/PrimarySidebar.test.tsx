import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppNavigationProvider, useAppNavigation } from "../navigation/AppNavigation";
import { PrimarySidebar } from "../shell/PrimarySidebar";

const openSettings = vi.fn();
const mocks = vi.hoisted(() => ({
  renderNewPrimitive: vi.fn(),
  switchToNewThread: vi.fn(),
}));

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@assistant-ui/react")>();
  return {
    ...actual,
    ThreadListPrimitive: {
      ...actual.ThreadListPrimitive,
      New: ({
        children,
        onClick,
        ...props
      }: React.ButtonHTMLAttributes<HTMLButtonElement>) => {
        mocks.renderNewPrimitive();
        return (
          <button
            {...props}
            onClick={(event) => {
              onClick?.(event);
              mocks.switchToNewThread();
            }}
          >
            {children}
          </button>
        );
      },
    },
  };
});

vi.mock("@/components/assistant-ui/thread-list", () => ({
  ThreadList: ({ onSelectThread }: { onSelectThread?: () => void }) => (
    <>
      <output aria-label="history selection callback">
        {String(onSelectThread !== undefined)}
      </output>
      <button type="button" onClick={onSelectThread}>
        Mock thread
      </button>
    </>
  ),
}));

describe("PrimarySidebar", () => {
  beforeEach(() => {
    mocks.renderNewPrimitive.mockReset();
    mocks.switchToNewThread.mockReset();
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
        <NavigationProbe />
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
    expect(screen.getByLabelText("history selection callback")).toHaveTextContent(
      "true",
    );

    const history = screen.getByRole("button", { name: "历史记录" });
    expect(history).toHaveAttribute("aria-expanded", "true");
    await user.click(history);
    expect(history).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Mock thread")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "连接器" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"plugins"}',
    );
    await user.click(history);
    await user.click(screen.getByRole("button", { name: "Mock thread" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"chat"}',
    );

    await user.click(screen.getByRole("button", { name: "连接器" }));
    await user.click(screen.getByRole("button", { name: "新建任务" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"chat"}',
    );
    expect(mocks.renderNewPrimitive).toHaveBeenCalled();
    expect(mocks.switchToNewThread).toHaveBeenCalledOnce();
  });
});

function NavigationProbe() {
  const navigation = useAppNavigation();
  return <output aria-label="location">{JSON.stringify(navigation.location)}</output>;
}
