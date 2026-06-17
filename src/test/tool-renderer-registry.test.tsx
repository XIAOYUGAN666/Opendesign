import { render, screen } from "@testing-library/react";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { describe, expect, it, vi } from "vitest";

import { ToolFallback } from "../features/chat/assistant-ui/ToolFallback";

describe("assistant-ui tool renderer fallback", () => {
  it("renders unknown MCP tools through the generic assistant-ui fallback", () => {
    render(
      <ToolFallback
        {...({
          type: "tool-call",
          toolCallId: "call-1",
          toolName: "mcp__future__unknown_tool",
          args: { query: "beam" },
          argsText: "{\"query\":\"beam\"}",
          result: { status: "ok" },
          status: { type: "complete" },
          addResult: vi.fn(),
          resume: vi.fn(),
          respondToApproval: vi.fn(),
        } as ToolCallMessagePartProps)}
      />,
    );

    expect(screen.getByLabelText("工具 mcp__future__unknown_tool")).toHaveTextContent(
      "mcp__future__unknown_tool",
    );
    expect(screen.getByText(/beam/)).toBeInTheDocument();
    expect(screen.getByText(/ok/)).toBeInTheDocument();
  });
});
