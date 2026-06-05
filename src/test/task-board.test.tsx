import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  mockAdminFetch,
  streamMocks,
} from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Persistent task board", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("renders the persistent task board from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_tasks: [
        {
          id: "task_design",
          subject: "Design task board shell",
          description: "Right-side collapsible panel",
          status: "in_progress",
          owner: "codex",
          worktree: "feature-a",
          blocked_by: [],
          updated_at: "2026-06-03T03:00:00Z",
        },
        {
          id: "task_verify",
          subject: "Run UI regression",
          status: "pending",
          owner: null,
          blocked_by: ["task_design"],
          updated_at: "2026-06-03T03:10:00Z",
        },
        {
          id: "task_docs",
          subject: "Document task board behavior",
          status: "failed",
          owner: "docs",
          worktree: "docs-failure",
          blocked_by: [],
          updated_at: "2026-06-03T03:20:00Z",
        },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Persistent task board");
    expect(within(board).getByText("任务看板")).toBeInTheDocument();
    expect(within(board).getByText("Design task board shell")).toBeInTheDocument();
    expect(within(board).getByText("codex")).toBeInTheDocument();
    expect(within(board).getByText("feature-a")).toBeInTheDocument();
    expect(within(board).getByText("Run UI regression")).toBeInTheDocument();
    expect(within(board).getAllByText("阻塞").length).toBeGreaterThan(0);
    expect(within(board).getByText("task_design")).toBeInTheDocument();
    expect(within(board).getByText("Document task board behavior")).toBeInTheDocument();
    expect(within(board).getAllByText("失败").length).toBeGreaterThan(0);
    expect(within(board).getByText("3 项任务")).toBeInTheDocument();
  });

  it("collapses and expands the persistent task board", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_tasks: [
        {
          id: "task_design",
          subject: "Design task board shell",
          status: "pending",
          owner: null,
          blocked_by: [],
        },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Persistent task board");
    fireEvent.click(within(board).getByRole("button", { name: "折叠任务看板" }));

    expect(within(board).queryByTestId("task-board-content")).not.toBeInTheDocument();
    expect(within(board).getByRole("button", { name: "展开任务看板" })).toBeInTheDocument();

    fireEvent.click(within(board).getByRole("button", { name: "展开任务看板" }));
    expect(within(board).getByTestId("task-board-content")).toBeInTheDocument();
    expect(within(board).getByText("Design task board shell")).toBeInTheDocument();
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

    const board = await screen.findByLabelText("Persistent task board");
    expect(within(board).queryByTestId("task-board-content")).not.toBeInTheDocument();
    expect(within(board).getByRole("button", { name: "展开任务看板" })).toBeInTheDocument();
  });

  it("filters and searches persistent tasks without mutating graph state", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_tasks: [
        {
          id: "task_design",
          subject: "Design task board shell",
          status: "completed",
          owner: "codex",
          blocked_by: [],
        },
        {
          id: "task_verify",
          subject: "Run UI regression",
          status: "pending",
          owner: null,
          blocked_by: ["task_design_missing"],
        },
        {
          id: "task_docs",
          subject: "Document task board behavior",
          status: "pending",
          owner: "docs",
          worktree: "docs-worktree",
          blocked_by: [],
        },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Persistent task board");
    fireEvent.click(within(board).getByRole("button", { name: "阻塞" }));
    expect(within(board).getByText("Run UI regression")).toBeInTheDocument();
    expect(within(board).queryByText("Document task board behavior")).not.toBeInTheDocument();

    fireEvent.click(within(board).getByRole("button", { name: "全部" }));
    fireEvent.change(within(board).getByPlaceholderText("搜索任务"), {
      target: { value: "docs-worktree" },
    });
    expect(within(board).getByText("Document task board behavior")).toBeInTheDocument();
    expect(within(board).queryByText("Run UI regression")).not.toBeInTheDocument();
  });
});



