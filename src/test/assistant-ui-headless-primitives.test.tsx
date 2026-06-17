import type { ReactNode } from "react";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react-streamdown", () => ({
  StreamdownTextPrimitive: () => <div data-testid="assistant-ui-streamdown" />,
}));

vi.mock("@assistant-ui/react", () => {
  function renderChildren(children: ReactNode | ((input: unknown) => ReactNode), input: unknown) {
    return typeof children === "function" ? children(input) : children;
  }

  return {
    AuiIf: ({ children }: { children: ReactNode }) => <>{children}</>,
    groupPartByType: (groups: unknown) => groups,
    ThreadPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <main aria-label="聊天线程">{children}</main>,
      Viewport: ({ children }: { children: ReactNode }) => <section>{children}</section>,
      Messages: ({
        children,
        components,
      }: {
        children?: (value: { message: { role: string; composer: { isEditing: boolean } } }) => ReactNode;
        components?: unknown;
      }) => {
        if (components) throw new Error("ThreadPrimitive.Messages components prop is deprecated");
        return <div aria-label="消息列表">{children?.({ message: { role: "assistant", composer: { isEditing: false } } })}</div>;
      },
      Empty: ({ children }: { children: ReactNode }) => <div>{children}</div>,
      ScrollToBottom: ({ children }: { children?: ReactNode }) => (
        <button type="button" aria-label="滚动到底部">{children}</button>
      ),
    },
    ComposerPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <form aria-label="消息输入区">{children}</form>,
      Input: (props: Record<string, unknown>) => <textarea aria-label="发送消息" {...props} />,
      Send: ({ children }: { children: ReactNode }) => <button type="submit" aria-label="发送消息">{children}</button>,
      Cancel: ({ children }: { children: ReactNode }) => <button type="button" aria-label="停止生成">{children}</button>,
      AddAttachment: ({ children }: { children: ReactNode }) => <button type="button" aria-label="添加附件">{children}</button>,
      Dictate: ({ children }: { children: ReactNode }) => <button type="button" aria-label="语音输入">{children}</button>,
      Attachments: ({
        children,
      }: {
        children?: (value: { attachment: { name: string } }) => ReactNode;
      }) => <>{children?.({ attachment: { name: "beam.png" } })}</>,
      AttachmentDropzone: ({ children }: { children: ReactNode }) => <div data-testid="attachment-dropzone">{children}</div>,
    },
    MessagePrimitive: {
      Root: ({ children }: { children: ReactNode }) => <article aria-label="消息">{children}</article>,
      Parts: ({ components }: { components?: unknown }) => {
        if (components) throw new Error("MessagePrimitive.Parts components prop is deprecated");
        return <div data-testid="message-parts" />;
      },
      GroupedParts: ({
        children,
      }: {
        children: (value: { part: Record<string, unknown>; children?: ReactNode }) => ReactNode;
      }) => (
        <div data-testid="grouped-parts">
          {children({
            part: { type: "group-reasoning", status: { type: "running" }, indices: [0] },
            children: children({ part: { type: "reasoning", text: "thinking", status: { type: "running" } } }),
          })}
          {children({
            part: { type: "group-tool", status: { type: "running" }, indices: [1] },
            children: children({
              part: {
                type: "tool-call",
                toolName: "web_search",
                toolCallId: "call-1",
                args: { query: "assistant-ui" },
                argsText: "{\"query\":\"assistant-ui\"}",
                status: { type: "running" },
              },
            }),
          })}
          {children({ part: { type: "text", text: "hello" } })}
        </div>
      ),
      Error: ({ children }: { children?: ReactNode }) => <div aria-label="消息错误">{children}</div>,
      Attachments: ({
        children,
      }: {
        children?: (value: { attachment: { name: string } }) => ReactNode;
      }) => <div aria-label="消息附件">{children?.({ attachment: { name: "beam.png" } })}</div>,
    },
    ErrorPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <div role="alert">{children}</div>,
      Message: () => <span>运行出错</span>,
    },
    ActionBarPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <div aria-label="消息操作">{children}</div>,
      Copy: ({ children }: { children: ReactNode }) => <button type="button" aria-label="复制消息">{children}</button>,
      Edit: ({ children }: { children: ReactNode }) => <button type="button" aria-label="编辑消息">{children}</button>,
      Reload: ({ children }: { children: ReactNode }) => <button type="button" aria-label="重新生成">{children}</button>,
      ExportMarkdown: ({ children }: { children: ReactNode }) => <button type="button" aria-label="导出 Markdown">{children}</button>,
    },
    AttachmentPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <span data-testid="attachment-root">{children}</span>,
      Name: () => <span>beam.png</span>,
      Remove: ({ children }: { children: ReactNode }) => <button type="button" aria-label="移除附件">{children}</button>,
    },
    ThreadListPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <aside aria-label="会话侧边栏">{children}</aside>,
      New: ({ children }: { children: ReactNode }) => <button type="button" aria-label="新讨论串">{children}</button>,
      Items: ({ children }: { children: (value: unknown) => ReactNode }) => <>{renderChildren(children, {})}</>,
    },
    ThreadListItemPrimitive: {
      Root: ({ children }: { children: ReactNode }) => <div data-testid="thread-list-item">{children}</div>,
      Trigger: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
      Title: () => <span>新聊天</span>,
      Archive: ({ children }: { children: ReactNode }) => <button type="button" aria-label="归档会话">{children}</button>,
      Delete: ({ children }: { children: ReactNode }) => <button type="button" aria-label="删除会话">{children}</button>,
    },
  };
});

import { Composer } from "../features/chat/ui/Composer";
import { Message } from "../features/chat/ui/Message";
import { OpenDesignChat } from "../features/chat/ui/OpenDesignChat";
import { ThreadSidebar } from "../features/chat/ui/ThreadSidebar";

afterEach(() => cleanup());

describe("assistant-ui headless primitives", () => {
  it("uses Thread, Message, ActionBar, Error, Reasoning, ToolGroup, and Streamdown without deprecated components props", () => {
    render(<OpenDesignChat threadId="thread-a" />);

    expect(screen.getByLabelText("聊天线程")).toBeInTheDocument();
    expect(screen.getByTestId("grouped-parts")).toBeInTheDocument();
    expect(screen.getByLabelText("推理过程")).toBeInTheDocument();
    expect(screen.getByLabelText("工具调用组")).toBeInTheDocument();
    expect(screen.getByText("web_search")).toBeInTheDocument();
    expect(screen.getByTestId("assistant-ui-streamdown")).toBeInTheDocument();
    expect(screen.getByLabelText("消息错误")).toBeInTheDocument();
    expect(screen.getByLabelText("消息操作")).toBeInTheDocument();
  });

  it("keeps attachment rendering and model selection in the lower composer row", () => {
    render(<Composer threadId="thread-a" />);

    const composer = screen.getByLabelText("消息输入区");
    const lowerRow = within(composer).getByLabelText("输入工具栏");
    expect(within(lowerRow).getByLabelText("添加附件")).toBeInTheDocument();
    expect(within(lowerRow).getByLabelText("模型选择")).toBeInTheDocument();
    expect(within(lowerRow).getByText("GPT-5.4 Nano")).toBeInTheDocument();
    expect(within(lowerRow).getByLabelText("配置 MCP")).toHaveAttribute("data-mcp-storage-thread", "thread-a");
    expect(within(lowerRow).getByLabelText("附件列表")).toHaveTextContent("beam.png");
  });

  it("uses assistant-ui ThreadList primitives for the sidebar", () => {
    render(<ThreadSidebar />);

    const sidebar = screen.getByLabelText("会话侧边栏");
    expect(within(sidebar).getByRole("button", { name: "新讨论串" })).toBeInTheDocument();
    expect(within(sidebar).getByRole("navigation", { name: "会话列表" })).toBeInTheDocument();
    expect(within(sidebar).getByTestId("thread-list-item")).toBeInTheDocument();
  });

  it("renders message parts independently for direct Message tests", () => {
    render(<Message />);

    expect(screen.getByLabelText("推理过程")).toBeInTheDocument();
    expect(screen.getByLabelText("工具调用组")).toBeInTheDocument();
    expect(screen.getByLabelText("消息操作")).toBeInTheDocument();
  });
});
