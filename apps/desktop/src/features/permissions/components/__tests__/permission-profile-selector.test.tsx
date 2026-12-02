import { fireEvent, render, screen } from "@testing-library/react";

import { PermissionProfileSelector } from "@/features/permissions/components/permission-profile-selector";

const ask = {
  profile: "ask_user" as const,
  revision: 1,
  schemaVersion: 1 as const,
  updatedAt: "2026-09-11T00:00:00Z",
};
const askSnapshot = {
  record: ask,
};
const full = { ...ask, profile: "full_access" as const };
const fullSnapshot = {
  record: full,
};

describe("PermissionProfileSelector", () => {
  // Popup interactions run against the real shadcn components in Playwright:
  // jsdom cannot reliably model the menu's layout and focus lifecycle.
  test("renders the authoritative profile and disables changes while saving", () => {
    const onSelect = jest.fn();
    const { rerender } = render(
      <PermissionProfileSelector
        state={{ phase: "ready", record: ask, snapshot: askSnapshot }}
        onSelect={onSelect}
      />,
    );
    const trigger = screen.getByRole("button", {
      name: "应用权限设置：请求批准",
    });
    expect(trigger).toBeEnabled();
    expect(trigger).toHaveTextContent(/^请求批准$/);
    expect(trigger.querySelectorAll("svg")).toHaveLength(1);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    rerender(
      <PermissionProfileSelector
        state={{ phase: "updating", record: ask, snapshot: askSnapshot }}
        onSelect={onSelect}
      />,
    );
    expect(trigger).toBeDisabled();
    fireEvent.click(trigger);
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  test("keeps the selected profile accessible when the trigger is icon-only", () => {
    render(
      <PermissionProfileSelector
        iconOnly
        state={{ phase: "ready", record: ask, snapshot: askSnapshot }}
        onSelect={jest.fn()}
      />,
    );
    const trigger = screen.getByRole("button", {
      name: "应用权限设置：请求批准",
    });
    expect(trigger.textContent).toBe("");
    expect(trigger).toHaveAttribute("title", "请求批准");
  });

  test("shows an existing Full Access selection without opening a new confirmation", () => {
    const onSelect = jest.fn();
    render(
      <PermissionProfileSelector
        state={{ phase: "ready", record: full, snapshot: fullSnapshot }}
        onSelect={onSelect}
      />,
    );
    expect(
      screen.queryByRole("dialog", { name: "开启完全访问？" }),
    ).not.toBeInTheDocument();
    expect(onSelect).not.toHaveBeenCalled();
  });

  test("does not invent Ask while the authority is loading or unavailable", () => {
    const { rerender } = render(
      <PermissionProfileSelector
        state={{ phase: "loading" }}
        onSelect={jest.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveAccessibleName("正在读取权限设置");
    expect(screen.getByRole("status").textContent).toBe("");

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
    expect(screen.getByRole("status")).toHaveTextContent("暂不可用");
  });

  test("shows a save error while retaining the freshly read profile", () => {
    const onSelect = jest.fn();
    render(
      <PermissionProfileSelector
        state={{
          phase: "ready",
          record: ask,
          snapshot: askSnapshot,
          saveError: {
            category: "PERMISSION_PROFILE_UNAVAILABLE",
            retryable: true,
          },
        }}
        onSelect={onSelect}
        onRetry={jest.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: /应用权限设置.*请求批准/ }),
    ).not.toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent(
      "未能确认更改，当前权限已刷新。",
    );
  });
});
