import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DeepAgentProgressSection } from "@/assistant/runStatus/DeepAgentProgressSection";

const mocks = vi.hoisted(() => ({
  todos: [] as Array<{ id?: string; content: string; status: string }>,
  assistantState: {
    thread: { isRunning: false, isLoading: false },
    threads: { mainThreadId: "thread-1" as string | undefined },
  },
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: () => mocks.todos,
}));

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mocks.assistantState) => unknown) =>
    selector(mocks.assistantState),
}));

describe("DeepAgentProgressSection", () => {
  beforeEach(() => {
    mocks.todos = [];
    mocks.assistantState.thread.isRunning = false;
    mocks.assistantState.thread.isLoading = false;
    mocks.assistantState.threads.mainThreadId = "thread-1";
  });

  it("renders empty, plan-creation, and loading states without fabricated todos", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DeepAgentProgressSection />);
    const trigger = screen.getByRole("button", { name: /任务进度/ });

    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    expect(screen.getByText("较长任务的执行计划将在这里显示。")).toBeInTheDocument();

    mocks.assistantState.thread.isRunning = true;
    rerender(<DeepAgentProgressSection />);
    expect(screen.getByRole("status", { name: "正在创建计划" })).toBeInTheDocument();

    mocks.assistantState.thread.isLoading = true;
    rerender(<DeepAgentProgressSection />);
    expect(screen.getByRole("status", { name: "正在加载任务进度" })).toBeInTheDocument();
    expect(screen.queryByText("较长任务的执行计划将在这里显示。")).not.toBeInTheDocument();
  });

  it("keeps source order and expresses all statuses without color alone", () => {
    mocks.todos = [
      { id: "a", content: "读取上下文", status: "completed" },
      { id: "b", content: "生成计划", status: "in_progress" },
      { id: "c", content: "并行校验", status: "in_progress" },
      { id: "d", content: "等待审批", status: "pending" },
      { id: "e", content: "兼容未来状态", status: "blocked_by_future_version" },
    ];

    render(<DeepAgentProgressSection />);
    const list = screen.getByRole("list", { name: "任务步骤" });
    const rows = within(list).getAllByRole("listitem");
    expect(
      rows.map((row) => row.querySelector('[data-slot="todo-content"]')?.textContent),
    ).toEqual(["读取上下文", "生成计划", "并行校验", "等待审批", "兼容未来状态"]);
    expect(screen.getByText("读取上下文")).toHaveClass("line-through");
    expect(within(rows[0]).getByText("已完成")).toHaveClass("sr-only");
    expect(within(rows[1]).getByText("进行中")).toHaveClass("sr-only");
    expect(within(rows[3]).getByText("待处理")).toHaveClass("sr-only");
    expect(within(rows[4]).getByText("未知状态")).toHaveClass("sr-only");
    expect(document.querySelectorAll('[data-animated="true"]')).toHaveLength(1);
    expect(rows[1].querySelector(".lucide-loader-circle")).toHaveClass(
      "animate-spin",
      "motion-reduce:animate-none",
    );
    expect(rows[2].querySelector(".lucide-loader-circle")).not.toHaveClass(
      "animate-spin",
    );
    expect(screen.getByLabelText("已完成 1 项，共 5 项")).toHaveTextContent("1/5");
  });

  it("auto-opens on first todos, respects manual collapse, and resets by thread", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DeepAgentProgressSection />);
    let trigger = screen.getByRole("button", { name: /任务进度/ });
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    mocks.todos = [{ content: "第一步", status: "in_progress" }];
    rerender(<DeepAgentProgressSection />);
    await waitFor(() => expect(trigger).toHaveAttribute("aria-expanded", "true"));

    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    mocks.todos = [{ content: "第一步", status: "completed" }];
    rerender(<DeepAgentProgressSection />);
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    mocks.assistantState.threads.mainThreadId = "thread-2";
    mocks.todos = [{ content: "新任务第一步", status: "pending" }];
    rerender(<DeepAgentProgressSection />);
    trigger = screen.getByRole("button", { name: /任务进度/ });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("新任务第一步")).toBeInTheDocument();
  });
});
