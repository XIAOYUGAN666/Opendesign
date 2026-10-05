import { render, screen } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";

import RootLayout, { metadata } from "@/app/layout";

jest.mock("next/font/google", () => ({
  Geist_Mono: () => ({ variable: "font-geist-mono-variable" }),
  Noto_Sans_SC: () => ({ variable: "font-noto-sans-sc-variable" }),
}));

jest.mock("@/components/theme-provider", () => ({
  ThemeProvider: ({
    children,
    ...props
  }: React.PropsWithChildren<Record<string, unknown>>) => (
    <div
      data-testid="theme-provider"
      data-theme-attribute={String(props.attribute)}
      data-theme-props={JSON.stringify(props)}
    >
      {children}
    </div>
  ),
}));

jest.mock("@/components/app-title-bar", () => ({
  TitleBar: () => <header data-testid="title-bar" />,
}));

jest.mock("@/components/app-sidebar", () => ({
  AppSidebar: () => <aside data-testid="app-sidebar" />,
}));

jest.mock("@/components/MyAssistant", () => ({
  MyAssistantProvider: ({ children }: { children: ReactNode }) => (
    <div data-testid="my-assistant-provider">{children}</div>
  ),
}));

jest.mock("@/components/api-server-provider", () => ({
  ApiServerProvider: ({ children }: { children: ReactNode }) => (
    <div data-testid="api-server-provider">{children}</div>
  ),
}));

jest.mock("@/components/ui/sidebar", () => ({
  SidebarProvider: ({ children }: { children: ReactNode }) => (
    <div data-testid="sidebar-provider">{children}</div>
  ),
  SidebarInset: ({ children }: { children: ReactNode }) => (
    <main aria-label="应用内容">{children}</main>
  ),
}));

describe("Next App Router root layout", () => {
  test("keeps one zh-CN document shell and persists global app chrome", () => {
    const layout = RootLayout({
      children: <div data-testid="route-child">Route child</div>,
    });
    const body = layout.props.children as ReactElement<{
      children?: ReactNode;
    }>;

    expect(layout.type).toBe("html");
    expect(layout.props.lang).toBe("zh-CN");
    expect(layout.props.suppressHydrationWarning).toBe(true);
    expect(layout.props.className).toBe(
      "font-noto-sans-sc-variable font-geist-mono-variable antialiased",
    );
    expect(body.type).toBe("body");
    expect(metadata.title).toBe("OpenDesign");

    render(body.props.children);
    expect(screen.getByTestId("title-bar")).toBeInTheDocument();
    expect(screen.getByTestId("app-sidebar")).toBeInTheDocument();
    expect(screen.getByTestId("my-assistant-provider")).toBeInTheDocument();
    expect(screen.getByTestId("api-server-provider")).toContainElement(
      screen.getByTestId("my-assistant-provider"),
    );
    expect(screen.getByTestId("my-assistant-provider")).toContainElement(
      screen.getByTestId("sidebar-provider"),
    );
    expect(screen.getByTestId("route-child")).toBeInTheDocument();
    expect(screen.getAllByRole("main")).toHaveLength(1);
  });

  test("passes the official shadcn theme settings to the provider", () => {
    const layout = RootLayout({ children: <div /> });
    const body = layout.props.children as ReactElement<{
      children?: ReactNode;
    }>;
    render(body.props.children);

    expect(screen.getByTestId("theme-provider")).toHaveAttribute(
      "data-theme-attribute",
      "class",
    );
  });
});
