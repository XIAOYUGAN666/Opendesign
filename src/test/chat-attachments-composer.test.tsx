import type { ReactNode } from "react";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react", () => ({
  AuiIf: ({ children }: { children: ReactNode }) => <>{children}</>,
  ComposerPrimitive: {
    Root: ({ children }: { children: ReactNode }) => (
      <form aria-label="消息输入区">{children}</form>
    ),
    Input: ({ placeholder }: { placeholder?: string }) => (
      <textarea aria-label="发送消息" placeholder={placeholder} />
    ),
    AddAttachment: ({ children }: { children: ReactNode }) => (
      <button type="button" aria-label="添加附件">{children}</button>
    ),
    Attachments: ({
      children,
      ...props
    }: {
      children: (input: { attachment: { name: string } }) => ReactNode;
    } & React.HTMLAttributes<HTMLDivElement>) => (
      <div {...props}>{children({ attachment: { name: "beam.png" } })}</div>
    ),
    Cancel: ({ children }: { children: ReactNode }) => (
      <button type="button" aria-label="停止生成">{children}</button>
    ),
    Dictate: ({ children }: { children: ReactNode }) => (
      <button type="button" aria-label="语音输入">{children}</button>
    ),
    AttachmentDropzone: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    Send: ({ children }: { children: ReactNode }) => (
      <button type="submit" aria-label="发送消息">{children}</button>
    ),
  },
  AttachmentPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <span>{children}</span>,
    Name: () => <span>beam.png</span>,
    Remove: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
  },
}));

import { Composer } from "../features/chat/ui/Composer";

describe("assistant-ui composer attachments", () => {
  it("keeps attachment controls in the assistant-ui composer", () => {
    render(<Composer threadId="thread-a" />);

    const composer = screen.getByLabelText("消息输入区");
    expect(within(composer).getByLabelText("添加附件")).toBeInTheDocument();
    expect(within(composer).getByLabelText("附件列表")).toHaveTextContent("beam.png");
    expect(within(composer).getByLabelText("配置 MCP")).toHaveAttribute(
      "data-mcp-storage-thread",
      "thread-a",
    );
  });
});
