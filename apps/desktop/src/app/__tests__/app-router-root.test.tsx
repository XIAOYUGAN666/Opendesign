import RootLayout, { metadata } from "@/app/layout";
import HomePage from "@/app/page";
import { render, screen } from "@testing-library/react";
import type { ReactElement } from "react";

jest.mock("@/app/_bootstrap/desktop-client-root", () => ({
  DesktopClientRoot: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

jest.mock("@/app/_workbench/workbench-route", () => ({
  WorkbenchRoute: () => <main>Root Workbench</main>,
}));

describe("Next App Router root", () => {
  test("defines the required zh-CN root layout and static metadata", () => {
    const layout = RootLayout({ children: <div>Page</div> });
    const body = layout.props.children as ReactElement;

    expect(layout.type).toBe("html");
    expect(layout.props.lang).toBe("zh-CN");
    expect(layout.props.suppressHydrationWarning).toBe(true);
    expect(body.type).toBe("body");
    expect(metadata.title).toBe("OpenDesign");
  });

  test("mounts Workbench directly at the root page", () => {
    render(<HomePage />);
    expect(screen.getByRole("main")).toHaveTextContent("Root Workbench");
  });
});
