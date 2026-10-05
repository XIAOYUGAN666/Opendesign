import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ModeToggle } from "@/components/mode-toggle";

const setTheme = jest.fn();

jest.mock("next-themes", () => ({
  useTheme: () => ({ setTheme }),
}));

jest.mock("@/components/ui/dropdown-menu", () => ({
  DropdownMenu: ({ children }: React.PropsWithChildren) => (
    <div>{children}</div>
  ),
  DropdownMenuTrigger: ({ children }: React.PropsWithChildren) => (
    <button aria-label="切换主题" type="button">
      {children}
    </button>
  ),
  DropdownMenuContent: ({ children }: React.PropsWithChildren) => (
    <div role="menu">{children}</div>
  ),
  DropdownMenuItem: ({
    children,
    onClick,
  }: React.PropsWithChildren<{ onClick?: () => void }>) => (
    <button role="menuitem" type="button" onClick={onClick}>
      {children}
    </button>
  ),
}));

describe("ModeToggle", () => {
  beforeEach(() => setTheme.mockClear());

  test("offers Light, Dark, and System choices through shadcn DropdownMenu", async () => {
    const user = userEvent.setup();
    render(<ModeToggle />);

    const trigger = screen.getByRole("button", { name: "切换主题" });
    await user.click(trigger);
    await user.click(screen.getByRole("menuitem", { name: "浅色" }));
    await user.click(trigger);
    await user.click(screen.getByRole("menuitem", { name: "深色" }));
    await user.click(trigger);
    await user.click(screen.getByRole("menuitem", { name: "跟随系统" }));

    expect(setTheme).toHaveBeenNthCalledWith(1, "light");
    expect(setTheme).toHaveBeenNthCalledWith(2, "dark");
    expect(setTheme).toHaveBeenNthCalledWith(3, "system");
  });
});
