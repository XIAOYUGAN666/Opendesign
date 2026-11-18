import { fireEvent, render, screen } from "@testing-library/react";

import { TodoListCard } from "@/components/assistant-ui/elements/todo-list";

const mockState = {
  threads: { mainThreadId: "thread-a" },
  thread: { isLoading: false, isRunning: true },
};
let mockTodos: unknown;
let mockError: unknown;
let mockInterrupt: unknown;

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mockState) => unknown) =>
    selector(mockState),
}));
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: () => mockTodos,
  useLangChainError: () => mockError,
  useLangChainInterruptState: () => mockInterrupt,
}));

beforeEach(() => {
  mockState.threads.mainThreadId = "thread-a";
  mockState.thread.isLoading = false;
  mockState.thread.isRunning = true;
  mockTodos = undefined;
  mockError = undefined;
  mockInterrupt = undefined;
});

it("shows the inline plan by default and restores focus on Escape", () => {
  mockTodos = [
    { content: "读取模型", status: "completed" },
    { content: "检查荷载", status: "in_progress" },
  ];
  render(<TodoListCard />);
  const trigger = screen.getByRole("button", {
    name: "收起任务列表，1/2 项已完成",
  });
  expect(trigger).toHaveAttribute("aria-expanded", "true");
  expect(trigger.querySelector('[data-slot="spinner"]')).toBeNull();
  const list = screen.getByRole("list", { name: "任务列表" });
  expect(list).toBeVisible();
  expect(screen.getByText("检查荷载").closest("li")).toHaveAttribute(
    "aria-current",
    "step",
  );

  fireEvent.keyDown(list, { key: "Escape" });
  expect(trigger).toHaveFocus();
  expect(trigger).toHaveAttribute("aria-expanded", "false");
  expect(trigger).toHaveTextContent("检查荷载");
  expect(screen.getByText("检查荷载")).toHaveClass("truncate");
  expect(trigger).toHaveAccessibleDescription("检查荷载");
  expect(trigger.querySelector('[data-slot="spinner"]')).toBeInTheDocument();
});

it("hides an absent or empty plan and hides old values during history hydration", () => {
  const view = render(<TodoListCard />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  mockTodos = [];
  view.rerender(<TodoListCard />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  mockTodos = [{ content: "旧任务", status: "pending" }];
  mockState.thread.isLoading = true;
  view.rerender(<TodoListCard />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

it("derives the active summary and completion count from the latest server snapshot", () => {
  mockTodos = [
    { content: "读取模型", status: "in_progress" },
    { content: "旧步骤", status: "pending" },
  ];
  const view = render(<TodoListCard />);
  fireEvent.click(screen.getByRole("button"));
  expect(
    screen.getByRole("button", { name: "查看任务列表，0/2 项已完成，执行中" }),
  ).toHaveTextContent("读取模型");

  mockTodos = [
    { content: "读取模型", status: "completed" },
    { content: "新增复核", status: "pending" },
  ];
  view.rerender(<TodoListCard />);
  expect(
    screen.getByRole("button", { name: "查看任务列表，1/2 项已完成，执行中" }),
  ).toHaveTextContent("新增复核");
  expect(screen.queryByText("旧步骤")).not.toBeInTheDocument();
  mockTodos = [{ content: "复核完成", status: "completed" }];
  view.rerender(<TodoListCard />);
  expect(
    screen.getByRole("button", { name: "查看任务列表，1/1 项已完成" }),
  ).toHaveTextContent("任务已完成");
});

it("shows the task summary after cancellation, interruption and failure", () => {
  mockTodos = [
    { content: "读取模型", status: "completed" },
    { content: "检查荷载", status: "in_progress" },
    { content: "检查荷载", status: "pending" },
  ];
  mockState.thread.isRunning = false;
  const view = render(<TodoListCard />);
  fireEvent.click(screen.getByRole("button"));
  expect(
    screen.getByRole("button", { name: "查看任务列表，1/3 项已完成" }),
  ).toHaveTextContent("检查荷载");
  expect(screen.getByRole("status")).toHaveTextContent("未完成");

  mockInterrupt = { value: { private: "not displayable" } };
  view.rerender(<TodoListCard />);
  expect(screen.getByRole("button")).toHaveTextContent("检查荷载");
  expect(screen.queryByText("等待确认")).not.toBeInTheDocument();
  mockError = new Error("sensitive error payload");
  view.rerender(<TodoListCard />);
  expect(screen.getByRole("button")).toHaveTextContent("检查荷载");
  expect(screen.getByRole("status")).toHaveTextContent("更新中断");
  expect(
    screen.queryByText(/sensitive|not displayable/u),
  ).not.toBeInTheDocument();
});

it.each([
  { secret: "private payload" },
  [{ content: "任务", status: "done" }],
  [{ content: 42, status: "pending" }],
  [null],
])("rejects malformed todo state without exposing it", (value) => {
  mockTodos = value;
  render(<TodoListCard />);
  expect(screen.getByRole("status")).toHaveTextContent("任务列表暂不可用");
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(screen.queryByText(/private payload/u)).not.toBeInTheDocument();
});
