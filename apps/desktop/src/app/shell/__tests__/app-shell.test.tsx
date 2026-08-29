import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { describe, expect, test } from "vitest";

import { createAppRoutes } from "@/app/router/app-router";

describe("AppShell", () => {
  test("keeps sidebar collapse state local and exposes the changed state accessibly", async () => {
    const user = userEvent.setup();
    const router = createMemoryRouter(createAppRoutes(), {
      initialEntries: ["/workbench"],
    });
    render(<RouterProvider router={router} />);

    const sidebar = screen.getByRole("navigation", { name: "主导航" });
    expect(sidebar).toHaveStyle({ width: "248px" });

    const collapse = screen.getByRole("button", { name: "收起侧边栏" });
    collapse.focus();
    expect(collapse).toHaveFocus();
    await user.click(collapse);

    expect(sidebar).toHaveStyle({ width: "56px" });
    expect(screen.getByRole("button", { name: "展开侧边栏" })).toBeVisible();
  });

  test("shows unavailable conversation controls without future navigation entries", () => {
    const router = createMemoryRouter(createAppRoutes(), {
      initialEntries: ["/workbench"],
    });
    render(<RouterProvider router={router} />);

    expect(screen.getByRole("button", { name: "正在连接…" })).toBeDisabled();
    expect(
      screen.getByText("对话历史将在 Agent Server 就绪后显示"),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: "插件" })).toBeNull();
    expect(screen.queryByRole("button", { name: "设置" })).toBeNull();
  });
});
