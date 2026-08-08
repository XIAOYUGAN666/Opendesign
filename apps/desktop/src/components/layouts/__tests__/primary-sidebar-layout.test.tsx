import { render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { PrimarySidebarLayout } from "@/components/layouts/primary-sidebar-layout";

describe("PrimarySidebarLayout", () => {
  test("renders sidebar content and exposes a collapse control without owning it", async () => {
    const onCollapsedChange = vi.fn();

    render(
      <PrimarySidebarLayout
        onCollapsedChange={onCollapsedChange}
        header={
          <button type="button" aria-label="折叠主侧边栏">
            折叠
          </button>
        }
      >
        <nav aria-label="工程任务列表">任务历史</nav>
      </PrimarySidebarLayout>,
    );

    expect(
      screen.getByRole("navigation", { name: "工程任务列表" }),
    ).toHaveTextContent("任务历史");
    expect(
      screen.getByRole("button", { name: "折叠主侧边栏" }),
    ).toBeInTheDocument();
  });

  test("can render in collapsed mode", () => {
    render(
      <PrimarySidebarLayout collapsed>
        <nav aria-label="工程任务列表">任务历史</nav>
      </PrimarySidebarLayout>,
    );

    expect(screen.getByTestId("primary-sidebar-layout")).toHaveAttribute(
      "data-collapsed",
      "true",
    );
  });
});
