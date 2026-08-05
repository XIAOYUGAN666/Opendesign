import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { ThreadList } from "@/components/assistant-ui/thread-list";
import { renderWithRuntime } from "@/testing/render-with-runtime";

describe("ThreadList", () => {
  test("exposes the task navigation and a visible new-task control", async () => {
    const user = userEvent.setup();

    renderWithRuntime(<ThreadList />);

    expect(
      screen.getByRole("navigation", { name: "工程任务列表" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "新建任务" }));

    expect(screen.getByRole("button", { name: "新建任务" })).toBeEnabled();
  });
});
