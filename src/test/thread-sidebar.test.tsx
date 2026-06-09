import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
    const threadButton = await within(history).findByRole("button", { name: /^继续结构优化/ });
    expect(threadButton).toHaveTextContent("idle");

    fireEvent.click(threadButton);

    expect(screen.getAllByText("thread-b").length).toBeGreaterThan(0);
  });

  it("uses the left sidebar for workspace navigation and current session metadata", async () => {
    render(<ChatLayout />);

    const workspaceNav = await screen.findByRole("navigation", { name: "OpenDesign 工作台导航" });
    const sidebar = screen.getByLabelText("会话侧边栏");
    expect(within(workspaceNav).getByRole("link", { name: "助手会话" })).toHaveAttribute("href", "/");
    expect(within(workspaceNav).getByRole("link", { name: "连接器" })).toHaveAttribute("href", "/connectors");
    expect(within(sidebar).getByTestId("sider-brand-logo")).toBeInTheDocument();
    expect(within(sidebar).queryByText("OD")).toBeNull();
    expect(within(sidebar).queryByText("本地 Agent 工作台")).toBeNull();
    expect(screen.getByRole("button", { name: "新聊天" }).closest(".sider-header")).not.toBeNull();
    expect(screen.getByRole("region", { name: "当前会话" })).toBeInTheDocument();
    expect(screen.getByText("线程 ID")).toBeInTheDocument();
    expect(screen.queryByText("Agent 服务")).toBeNull();
    expect(screen.queryByText("agent")).toBeNull();
  });

  it("labels the sidebar as the conversation sidebar and keeps core controls visible", async () => {
    render(<ChatLayout />);

    const sidebar = await screen.findByLabelText("会话侧边栏");
    expect(within(sidebar).getByText("OpenDesign")).toBeInTheDocument();
    expect(within(sidebar).getByRole("button", { name: "新聊天" })).toBeInTheDocument();
    expect(within(sidebar).getByRole("searchbox", { name: "搜索历史会话" })).toBeInTheDocument();
    expect(within(sidebar).getByRole("button", { name: "刷新历史会话" })).toBeInTheDocument();
  });

  it("collapses and expands thread history without removing session metadata", async () => {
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

    expect(await screen.findByTestId("thread-history-scroll")).toBeInTheDocument();
    const collapseButton = screen.getByRole("button", { name: "折叠历史会话" });
    fireEvent.click(collapseButton);

    expect(screen.getByRole("region", { name: "当前会话" })).toBeInTheDocument();
    expect(screen.queryByTestId("thread-history-scroll")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "展开历史会话" }));
    expect(await screen.findByTestId("thread-history-scroll")).toBeInTheDocument();
  });

  it("deletes a thread after confirmation and falls back to a new chat when deleting the active thread", async () => {
    streamMocks.stream.threadId = "thread-a";
    streamMocks.threadsSearch.mockResolvedValue([
      {
        thread_id: "thread-a",
        updated_at: "2026-06-03T08:00:00Z",
        state_updated_at: "2026-06-03T08:05:00Z",
        status: "idle",
        values: {
          messages: [{ type: "human", content: "当前会话标题" }],
        },
      },
    ]);
    vi.stubGlobal("confirm", vi.fn(() => true));

    render(<ChatLayout />);

    const history = await screen.findByTestId("thread-history-scroll");
    fireEvent.click(within(history).getByRole("button", { name: /删除会话 当前会话标题/ }));

    expect(streamMocks.threadsDelete).toHaveBeenCalledWith("thread-a");
    expect((await screen.findAllByText("新线程")).length).toBeGreaterThan(0);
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



