import { render, screen } from "@testing-library/react";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { describe, expect, it, vi } from "vitest";

import { ToolFallback } from "../features/chat/assistant-ui/ToolFallback";

function props(status: ToolCallMessagePartProps["status"]): ToolCallMessagePartProps {
  return {
    type: "tool-call",
    toolCallId: "call-1",
    toolName: "web_search",
    args: { query: "assistant-ui" },
    argsText: "{\"query\":\"assistant-ui\"}",
    status,
    addResult: vi.fn(),
    resume: vi.fn(),
    respondToApproval: vi.fn(),
  } as ToolCallMessagePartProps;
}

describe("assistant-ui tool call parts", () => {
  it("renders official tool-call statuses", () => {
    const { rerender } = render(<ToolFallback {...props({ type: "running" })} />);
    expect(screen.getByText("运行中")).toBeInTheDocument();

    rerender(<ToolFallback {...props({ type: "requires-action", reason: "interrupt" })} />);
    expect(screen.getByText("等待操作")).toBeInTheDocument();

    rerender(<ToolFallback {...props({ type: "complete" })} />);
    expect(screen.getByText("完成")).toBeInTheDocument();
  });
});
