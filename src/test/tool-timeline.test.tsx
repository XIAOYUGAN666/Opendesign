import { render, screen, within } from "@testing-library/react";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { describe, expect, it, vi } from "vitest";

import { ToolFallback } from "../features/chat/assistant-ui/ToolFallback";

function toolProps(overrides: Partial<ToolCallMessagePartProps> = {}): ToolCallMessagePartProps {
  return {
    type: "tool-call",
    toolCallId: "call-1",
    toolName: "mcp__rfem__create_model",
    args: { model_name: "工字钢梁_1m" },
    argsText: JSON.stringify({ model_name: "工字钢梁_1m" }),
    status: { type: "complete" },
    addResult: vi.fn(),
    resume: vi.fn(),
    respondToApproval: vi.fn(),
    ...overrides,
  } as ToolCallMessagePartProps;
}

describe("assistant-ui tool fallback", () => {
  it("renders tool calls through assistant-ui message parts without a legacy timeline", () => {
    render(<ToolFallback {...toolProps({ result: { status: "created" } })} />);

    const card = screen.getByLabelText("工具 mcp__rfem__create_model");
    expect(within(card).getByText("mcp__rfem__create_model")).toBeInTheDocument();
    expect(within(card).getByText("完成")).toBeInTheDocument();
    expect(within(card).getByText(/工字钢梁_1m/)).toBeInTheDocument();
    expect(within(card).getByText(/created/)).toBeInTheDocument();
    expect(screen.queryByText("Tool Timeline")).not.toBeInTheDocument();
  });

  it("uses accessible labels for running and error states", () => {
    const { rerender } = render(<ToolFallback {...toolProps({ status: { type: "running" } })} />);

    expect(screen.getByText("运行中")).toBeInTheDocument();

    rerender(<ToolFallback {...toolProps({ isError: true, result: "RFEM API unavailable" })} />);
    expect(screen.getByText("错误")).toBeInTheDocument();
    expect(screen.getByText("RFEM API unavailable")).toBeInTheDocument();
  });
});
