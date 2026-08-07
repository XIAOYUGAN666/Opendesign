import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { Thread } from "@/components/assistant-ui/thread";
import { renderWithRuntime } from "@/testing/render-with-runtime";

describe("Thread", () => {
  test("can render the message viewport without its internal composer", () => {
    const { container } = renderWithRuntime(<Thread showComposer={false} />);

    expect(container.querySelector(".thread-viewport")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "发送任务消息" })).toBeNull();
  });

  test("submits a task message through the empty-thread composer", async () => {
    const user = userEvent.setup();

    renderWithRuntime(<Thread />);

    await user.type(
      screen.getByRole("textbox", { name: "发送任务消息" }),
      "请创建钢结构任务",
    );
    await user.keyboard("{Enter}");

    expect(screen.getByText("请创建钢结构任务")).toBeInTheDocument();
  });

  test("renders Markdown safely through MarkdownText", async () => {
    const user = userEvent.setup();
    const { container } = renderWithRuntime(<Thread />);

    await user.type(
      screen.getByRole("textbox", { name: "发送任务消息" }),
      "## 计算结果",
    );
    await user.keyboard("{Shift>}{Enter}{/Shift}");
    await user.paste(
      "<script>alert(1)</script> [不安全链接](javascript:alert(1))",
    );
    await user.keyboard("{Enter}");

    expect(
      screen.getByRole("heading", { name: "计算结果" }),
    ).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(screen.queryByRole("link", { name: "不安全链接" })).toBeNull();
  });
});
