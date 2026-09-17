import * as mockReact from "react";
import { fireEvent, render, screen } from "@testing-library/react";

import { PermissionProfileSelector } from "@/components/chat/permission-profile-selector";
import { acknowledgeFullAccessWarning } from "@/lib/permissions/full-access-warning-preference";

jest.mock("@/components/ui/dropdown-menu", () => {
  const MenuContext = mockReact.createContext<{
    open: boolean;
    setOpen: mockReact.Dispatch<mockReact.SetStateAction<boolean>>;
  } | null>(null);
  const RadioGroupContext = mockReact.createContext<{
    value: string;
    onValueChange: (value: string) => void;
  } | null>(null);

  function DropdownMenu({ children }: mockReact.PropsWithChildren) {
    const [open, setOpen] = mockReact.useState(false);
    return (
      <MenuContext.Provider value={{ open, setOpen }}>
        {children}
      </MenuContext.Provider>
    );
  }

  function DropdownMenuTrigger({ render }: { render: mockReact.ReactElement }) {
    const menu = mockReact.useContext(MenuContext);
    const trigger = render as mockReact.ReactElement<
      mockReact.HTMLAttributes<HTMLElement>
    >;
    return mockReact.cloneElement(trigger, {
      onClick: (event: mockReact.MouseEvent<HTMLElement>) => {
        trigger.props.onClick?.(event);
        menu?.setOpen((current) => !current);
      },
      "aria-expanded": menu?.open,
    });
  }

  function DropdownMenuContent({ children }: mockReact.PropsWithChildren) {
    const menu = mockReact.useContext(MenuContext);
    return menu?.open ? <div role="menu">{children}</div> : null;
  }

  function DropdownMenuRadioGroup({
    value,
    onValueChange,
    children,
  }: mockReact.PropsWithChildren<{
    value: string;
    onValueChange: (value: string) => void;
  }>) {
    return (
      <RadioGroupContext.Provider value={{ value, onValueChange }}>
        {children}
      </RadioGroupContext.Provider>
    );
  }

  function DropdownMenuRadioItem({
    value,
    disabled,
    onClick,
    children,
  }: mockReact.PropsWithChildren<{
    value: string;
    disabled?: boolean;
    onClick?: (event: mockReact.MouseEvent) => void;
  }>) {
    const group = mockReact.useContext(RadioGroupContext);
    const menu = mockReact.useContext(MenuContext);
    return (
      <button
        type="button"
        role="menuitemradio"
        aria-checked={group?.value === value}
        disabled={disabled}
        onClick={(event) => {
          if (disabled) return;
          onClick?.(event);
          group?.onValueChange(value);
          menu?.setOpen(false);
        }}
      >
        {children}
      </button>
    );
  }

  return {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuGroup: ({ children }: mockReact.PropsWithChildren) => (
      <div>{children}</div>
    ),
    DropdownMenuLabel: ({ children }: mockReact.PropsWithChildren) => (
      <div>{children}</div>
    ),
    DropdownMenuRadioGroup,
    DropdownMenuRadioItem,
    DropdownMenuSeparator: () => <hr />,
    DropdownMenuTrigger,
  };
});

const ask = {
  profile: "ask_user" as const,
  revision: 1,
  schemaVersion: 1 as const,
  updatedAt: "2026-09-11T00:00:00Z",
};
const askSnapshot = {
  record: ask,
  transition: {
    schemaVersion: 1 as const,
    state: "ready" as const,
    targetProfile: null,
    errorCategory: null,
  },
};
const full = { ...ask, profile: "full_access" as const };
const fullSnapshot = {
  record: full,
  transition: {
    schemaVersion: 1 as const,
    state: "ready" as const,
    targetProfile: null,
    errorCategory: null,
  },
};

describe("PermissionProfileSelector", () => {
  beforeEach(() => window.localStorage.clear());
  test("shows a compact trigger and opens the exact Chinese choices", () => {
    const onSelect = jest.fn();
    render(
      <PermissionProfileSelector
        state={{ phase: "ready", record: ask, snapshot: askSnapshot }}
        onSelect={onSelect}
      />,
    );

    const trigger = screen.getByRole("button", {
      name: /应用权限设置.*请求批准/,
    });
    expect(trigger).toBeInTheDocument();
    expect(screen.queryByRole("menuitemradio")).not.toBeInTheDocument();

    fireEvent.click(trigger);

    expect(
      screen.getByRole("menuitemradio", { name: /请求批准/ }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("在 E2B 离线隔离环境内工作；风险动作询问你"),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("menuitemradio", { name: /帮我批准/ }));
    expect(onSelect).toHaveBeenCalledWith("auto_review");
  });

  test("requires an explicit warning confirmation before selecting full access", () => {
    const onSelect = jest.fn();
    render(
      <PermissionProfileSelector
        state={{ phase: "ready", record: ask, snapshot: askSnapshot }}
        onSelect={onSelect}
      />,
    );

    fireEvent.click(
      screen.getByRole("button", { name: /应用权限设置.*请求批准/ }),
    );
    const fullAccess = screen.getByRole("menuitemradio", {
      name: /完全访问权限/,
    });
    expect(fullAccess).toBeEnabled();
    fireEvent.click(fullAccess);
    expect(screen.getByText("要开启完全访问权限吗？")).toBeInTheDocument();
    expect(onSelect).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "确认并切换" }));
    expect(onSelect).toHaveBeenCalledWith("full_access");
  });

  test("does not invent Ask while the authority is loading or unavailable", () => {
    const { rerender } = render(
      <PermissionProfileSelector
        state={{ phase: "loading" }}
        onSelect={jest.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("正在读取权限设置");

    rerender(
      <PermissionProfileSelector
        state={{
          phase: "unavailable",
          record: null,
          snapshot: null,
          error: {
            category: "PERMISSION_PROFILE_UNAVAILABLE",
            retryable: true,
          },
        }}
        onSelect={jest.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("权限设置暂时不可用");
  });

  test("rechecks the warning when an acknowledged Full Access preference is lost", () => {
    acknowledgeFullAccessWarning();
    const { rerender } = render(
      <PermissionProfileSelector
        state={{ phase: "ready", record: full, snapshot: fullSnapshot }}
        onSelect={jest.fn()}
      />,
    );

    expect(
      screen.queryByText("要开启完全访问权限吗？"),
    ).not.toBeInTheDocument();

    window.localStorage.clear();
    rerender(
      <PermissionProfileSelector
        state={{ phase: "ready", record: full, snapshot: fullSnapshot }}
        onSelect={jest.fn()}
      />,
    );

    expect(screen.getByText("要开启完全访问权限吗？")).toBeInTheDocument();
  });

  test("keeps the current profile disabled while recovery is blocked", () => {
    const onSelect = jest.fn();
    render(
      <PermissionProfileSelector
        state={{
          phase: "recovery-blocked",
          record: ask,
          snapshot: askSnapshot,
          error: {
            category: "SANDBOX_CLEANUP_REQUIRED",
            retryable: true,
          },
        }}
        onSelect={onSelect}
        onRetry={jest.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: /应用权限设置.*请求批准/ }),
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: "重试切换" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(
      "远程环境清理尚未确认，发送已暂停。",
    );
  });
});
