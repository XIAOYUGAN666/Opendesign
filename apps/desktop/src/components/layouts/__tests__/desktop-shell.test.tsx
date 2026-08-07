import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { DesktopShell } from "@/components/layouts/desktop-shell";

describe("DesktopShell", () => {
  test("renders title bar, sidebar and workspace slots without owning feature content", () => {
    render(
      <DesktopShell
        sidebar={<nav aria-label="工程任务列表" />}
        titleBar={<header aria-label="窗口标题栏" />}
      >
        <section aria-label="当前工作区" />
      </DesktopShell>,
    );

    expect(
      screen.getByRole("banner", { name: "窗口标题栏" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "工程任务列表" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "当前工作区" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Chat")).toBeNull();
    expect(screen.queryByText("MCP")).toBeNull();
    expect(screen.queryByText("Settings")).toBeNull();
  });
});
