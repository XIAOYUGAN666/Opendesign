import type { ReactNode } from "react";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../features/chat/runtime/OpenDesignRuntimeProvider", () => ({
  OpenDesignRuntimeProvider: ({ children }: { children: ReactNode }) => <>{children}</>,
}));

vi.mock("@assistant-ui/react", () => ({
  AuiIf: ({ children }: { children: ReactNode }) => <>{children}</>,
  ThreadPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <main aria-label="聊天线程">{children}</main>,
    Viewport: ({ children }: { children: ReactNode }) => <section>{children}</section>,
    Messages: () => <div aria-label="消息列表" />,
    Empty: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    ScrollToBottom: () => <button type="button">滚到底部</button>,
  },
  ComposerPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <form aria-label="消息输入区">{children}</form>,
    Input: (props: Record<string, unknown>) => <textarea aria-label="发送消息" {...props} />,
    Send: ({ children }: { children: ReactNode }) => <button type="submit">{children}</button>,
    Cancel: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    AddAttachment: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Dictate: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    AttachmentDropzone: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    Attachments: ({
      children,
      ...props
    }: {
      children?: (value: { attachment: { name: string } }) => ReactNode;
    } & React.HTMLAttributes<HTMLDivElement>) => (
      <div {...props}>{children?.({ attachment: { name: "beam.png" } })}</div>
    ),
  },
  AttachmentPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <span>{children}</span>,
    Name: () => <span>beam.png</span>,
    Remove: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
  },
  MessagePrimitive: {
    Root: ({ children }: { children: ReactNode }) => <article>{children}</article>,
    Parts: () => <div>message parts</div>,
    Error: () => null,
  },
  ActionBarPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    Copy: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Edit: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Reload: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    ExportMarkdown: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
  },
  ThreadListPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <aside aria-label="会话侧边栏">{children}</aside>,
    New: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Items: ({ children }: { children: () => ReactNode }) => <>{children()}</>,
  },
  ThreadListItemPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    Trigger: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Title: () => <span>新聊天</span>,
    Archive: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Delete: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
  },
}));

import { ChatLayout } from "../components/ChatLayout";

afterEach(() => cleanup());

describe("Chat layout", () => {
  it("renders the assistant-ui base layout without legacy agent state panels", async () => {
    render(<ChatLayout />);

    expect(await screen.findByLabelText("OpenDesign chat")).toBeInTheDocument();
    expect(screen.getByLabelText("会话侧边栏")).toBeInTheDocument();
    expect(screen.getByText("今天我能帮你什么？")).toBeInTheDocument();
    expect(screen.getByLabelText("消息输入区")).toBeInTheDocument();
    expect(screen.queryByLabelText("Agent State")).not.toBeInTheDocument();
    expect(screen.queryByText("TaskBoard")).not.toBeInTheDocument();
  });

  it("uses assistant-ui MCP entry inside the composer", async () => {
    render(<ChatLayout />);

    const composer = await screen.findByLabelText("消息输入区");
    expect(within(composer).getByLabelText("配置 MCP")).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "MCP 线程设置" })).not.toBeInTheDocument();
  });
});
