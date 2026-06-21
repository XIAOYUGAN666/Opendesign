import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AssistantShell } from "../assistant/AssistantShell";

vi.mock("@/components/assistant-ui/thread-list", () => ({
  ThreadList: () => <nav aria-label="会话列表" />,
}));

vi.mock("@/assistant/ThreadView", () => ({
  ThreadView: () => <section aria-label="智能体线程" />,
}));

describe("AssistantShell", () => {
  it("renders a thread list beside the active thread", () => {
    render(<AssistantShell toolsPanel={<div>MCP 工具</div>} />);

    expect(screen.getByLabelText("MCP 与历史会话")).toBeInTheDocument();
    expect(screen.getByLabelText("会话列表")).toBeInTheDocument();
    expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();
    expect(screen.getByText("MCP 工具")).toBeInTheDocument();
  });
});
