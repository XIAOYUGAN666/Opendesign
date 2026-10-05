import { render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { ThemeProvider } from "@/components/theme-provider";

const nextThemesProvider = jest.fn(
  ({
    children,
    ...props
  }: React.PropsWithChildren<Record<string, unknown>>) => (
    <div data-provider-props={JSON.stringify(props)}>{children}</div>
  ),
);

jest.mock("next-themes", () => ({
  ThemeProvider: (props: React.PropsWithChildren<Record<string, unknown>>) =>
    nextThemesProvider(props),
}));

describe("ThemeProvider", () => {
  beforeEach(() => nextThemesProvider.mockClear());

  test("passes the shadcn Next.js theme contract through to next-themes", () => {
    render(
      <ThemeProvider
        attribute="class"
        defaultTheme="system"
        disableTransitionOnChange
        enableSystem
      >
        <span>主题内容</span>
      </ThemeProvider>,
    );

    expect(screen.getByText("主题内容")).toBeInTheDocument();
    expect(nextThemesProvider).toHaveBeenCalledWith(
      expect.objectContaining({
        attribute: "class",
        defaultTheme: "system",
        disableTransitionOnChange: true,
        enableSystem: true,
      }),
    );
  });

  test("does not depend on the removed custom theme store", () => {
    const source = readFileSync(
      resolve(__dirname, "..", "theme-provider.tsx"),
      "utf8",
    );

    expect(source).not.toContain("theme-store");
  });
});
