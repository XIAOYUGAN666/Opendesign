import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { SidebarProvider } from "@/components/ui/sidebar";
import { PrimarySidebar } from "@/components/app/primary-sidebar";

jest.mock("@/hooks/use-mobile", () => ({
  useIsMobile: () => false,
}));

describe("PrimarySidebar", () => {
  test("composes the official Sidebar with only the current Chat item", () => {
    render(
      <SidebarProvider>
        <PrimarySidebar />
      </SidebarProvider>,
    );

    expect(
      screen.getByRole("navigation", { name: "主导航" }),
    ).toBeInTheDocument();
    expect(screen.getByText("OpenDesign")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Chat" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.queryByText("设置")).not.toBeInTheDocument();
    expect(screen.queryByText("插件")).not.toBeInTheDocument();
  });

  test("the official trigger toggles the sidebar state", async () => {
    const user = userEvent.setup();
    render(
      <SidebarProvider>
        <PrimarySidebar />
      </SidebarProvider>,
    );

    const sidebar = document.querySelector('[data-slot="sidebar"]');
    expect(sidebar).not.toBeNull();
    expect(sidebar).toHaveAttribute("data-state", "expanded");
    await user.click(screen.getByRole("button", { name: "Toggle Sidebar" }));
    expect(sidebar).toHaveAttribute("data-state", "collapsed");
  });
});
