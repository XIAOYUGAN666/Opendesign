import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { AppRootRoute } from "@/app/routes/app/root";
import { renderWithRuntime } from "@/testing/render-with-runtime";

describe("AppRootRoute", () => {
  test("composes the shell, task history, current conversation and composer dock", () => {
    renderWithRuntime(<AppRootRoute />);

    expect(
      screen.getByRole("banner", { name: "窗口标题栏" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "工程任务列表" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "当前对话" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "发送消息" })).toBeInTheDocument();
  });
});
