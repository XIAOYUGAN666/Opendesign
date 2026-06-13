import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { mockAdminFetch, streamMocks } from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Current plan board", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("renders the current Deep Agents todo plan from stream values", async () => {
    streamMocks.stream.values = {
      messages: [],
      todos: [
        { content: "Read RFEM docs", status: "completed" },
        { content: "Create model", status: "in_progress" },
        { content: "Run verification", status: "pending" },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Current plan board");
    expect(within(board).getByText("运行计划")).toBeInTheDocument();
    expect(within(board).getByText("当前计划")).toBeInTheDocument();
    expect(within(board).getByText("Read RFEM docs")).toBeInTheDocument();
    expect(within(board).getByText("Create model")).toBeInTheDocument();
    expect(within(board).getByText("Run verification")).toBeInTheDocument();
    expect(within(board).getByText("3 项计划")).toBeInTheDocument();
    expect(within(board).getAllByText("已完成").length).toBeGreaterThan(0);
    expect(within(board).getAllByText("进行中").length).toBeGreaterThan(0);
    expect(within(board).getAllByText("待处理").length).toBeGreaterThan(0);
  });

  it("collapses and expands the current plan board", async () => {
    streamMocks.stream.values = {
      messages: [],
      todos: [{ content: "Create model", status: "pending" }],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Current plan board");
    fireEvent.click(within(board).getByRole("button", { name: "折叠任务看板" }));

    expect(within(board).queryByTestId("task-board-content")).not.toBeInTheDocument();
    expect(within(board).getByRole("button", { name: "展开任务看板" })).toBeInTheDocument();

    fireEvent.click(within(board).getByRole("button", { name: "展开任务看板" }));
    expect(within(board).getByTestId("task-board-content")).toBeInTheDocument();
    expect(within(board).getByText("Create model")).toBeInTheDocument();
  });

  it("defaults to collapsed on narrow screens so it does not cover the composer", async () => {
    vi.stubGlobal("matchMedia", (query: string) =>
      ({
        matches: query.includes("max-width: 980px"),
        media: query,
        onchange: null,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => false,
      }) as MediaQueryList,
    );

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Current plan board");
    expect(within(board).queryByTestId("task-board-content")).not.toBeInTheDocument();
    expect(within(board).getByRole("button", { name: "展开任务看板" })).toBeInTheDocument();
  });

  it("shows an empty current plan without legacy persistent task controls", async () => {
    render(<ChatLayout />);

    const board = await screen.findByLabelText("Current plan board");
    expect(within(board).getByText("暂无当前计划")).toBeInTheDocument();
    expect(within(board).queryByText("持久任务")).not.toBeInTheDocument();
    expect(within(board).queryByPlaceholderText("搜索任务")).not.toBeInTheDocument();
    expect(within(board).queryByRole("button", { name: "全部" })).not.toBeInTheDocument();
  });
});
