import { fireEvent, render, screen } from "@testing-library/react";

import { PermissionProfileSelector } from "@/components/chat/permission-profile-selector";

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

describe("PermissionProfileSelector", () => {
  beforeEach(() => window.localStorage.clear());
  test("shows the exact Chinese Ask and Auto choices and sends only supported changes", () => {
    const onSelect = jest.fn();
    render(
      <PermissionProfileSelector
        state={{ phase: "ready", record: ask, snapshot: askSnapshot }}
        onSelect={onSelect}
      />,
    );

    expect(screen.getByText("请求批准")).toBeInTheDocument();
    expect(
      screen.getByText("在 E2B 离线隔离环境内工作；风险动作询问你"),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /帮我批准/ }));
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

    const fullAccess = screen.getByRole("button", { name: /完全访问权限/ });
    expect(fullAccess).not.toBeDisabled();
    fireEvent.click(fullAccess);
    expect(screen.getByText("确认完全访问权限")).toBeInTheDocument();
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
});
