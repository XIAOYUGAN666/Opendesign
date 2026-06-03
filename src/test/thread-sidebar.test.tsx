import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import {
  mockAdminFetch,
  streamMocks,
} from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Thread sidebar", () => {
  beforeEach(() => {
    mockAdminFetch();
  });



  it("renders thread history and switches to a selected thread", async () => {
    streamMocks.stream.threadId = null as never;
    streamMocks.threadsSearch.mockResolvedValue([
      {
        thread_id: "thread-b",
        updated_at: "2026-06-03T08:00:00Z",
        state_updated_at: "2026-06-03T08:05:00Z",
        status: "idle",
        values: {
          messages: [{ type: "human", content: "继续结构优化" }],
        },
      },
    ]);

    render(<ChatLayout />);

    const history = await screen.findByTestId("thread-history-list");
    const threadButton = await within(history).findByRole("button", { name: /继续结构优化/ });
    expect(threadButton).toHaveTextContent("idle");

    fireEvent.click(threadButton);

    expect(screen.getAllByText("thread-b").length).toBeGreaterThan(0);
  });

  it("filters thread history by title", async () => {
    streamMocks.stream.threadId = null as never;
    streamMocks.threadsSearch.mockResolvedValue([
      {
        thread_id: "thread-structure",
        updated_at: "2026-06-03T08:00:00Z",
        state_updated_at: "2026-06-03T08:05:00Z",
        status: "idle",
        values: {
          messages: [{ type: "human", content: "继续结构优化" }],
        },
      },
      {
        thread_id: "thread-ui",
        updated_at: "2026-06-03T09:00:00Z",
        state_updated_at: "2026-06-03T09:05:00Z",
        status: "idle",
        values: {
          messages: [{ type: "human", content: "分析前端界面" }],
        },
      },
    ]);

    render(<ChatLayout />);

    const history = await screen.findByTestId("thread-history-list");
    expect(await within(history).findByText("继续结构优化")).toBeInTheDocument();
    expect(within(history).getByText("分析前端界面")).toBeInTheDocument();

    fireEvent.change(screen.getByRole("searchbox", { name: "搜索历史会话" }), {
      target: { value: "前端" },
    });

    expect(within(history).queryByText("继续结构优化")).not.toBeInTheDocument();
    expect(within(history).getByText("分析前端界面")).toBeInTheDocument();
  });
});



