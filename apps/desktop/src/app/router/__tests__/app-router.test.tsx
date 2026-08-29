import { render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { describe, expect, test } from "vitest";

import { createAppRoutes } from "@/app/router/app-router";

describe("AppRouter", () => {
  test("redirects the application root to the workbench inside the shared shell", async () => {
    const router = createMemoryRouter(createAppRoutes(), {
      initialEntries: ["/"],
    });

    render(<RouterProvider router={router} />);

    await waitFor(() =>
      expect(router.state.location.pathname).toBe("/workbench"),
    );
    expect(screen.getByRole("banner", { name: "窗口标题栏" })).toBeVisible();
    expect(screen.getByRole("navigation", { name: "主导航" })).toBeVisible();
    expect(screen.getByRole("main", { name: "工作台" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "插件" })).toBeNull();
    expect(screen.queryByRole("button", { name: "设置" })).toBeNull();
  });
});
