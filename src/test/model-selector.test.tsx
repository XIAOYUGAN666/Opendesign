import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react", () => ({
  ComposerPrimitive: {
    Root: ({ children }: { children: ReactNode }) => (
      <form aria-label="消息输入区">{children}</form>
    ),
    Input: () => <textarea aria-label="发送消息" />,
    AddAttachment: ({ children }: { children: ReactNode }) => (
      <button type="button" aria-label="添加附件">{children}</button>
    ),
    Attachments: () => <div aria-label="附件列表" />,
    Cancel: ({ children }: { children: ReactNode }) => (
      <button type="button" aria-label="停止生成">{children}</button>
    ),
    Send: ({ children }: { children: ReactNode }) => (
      <button type="submit" aria-label="发送消息">{children}</button>
    ),
  },
}));

import { Composer } from "../features/chat/ui/Composer";

describe("assistant-ui composer model controls", () => {
  it("does not render the legacy model selector dialog", () => {
    render(<Composer threadId="thread-a" />);

    expect(screen.getByLabelText("消息输入区")).toBeInTheDocument();
    expect(screen.queryByRole("dialog", { name: "选择模型" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /模型选择/ })).not.toBeInTheDocument();
  });
});
