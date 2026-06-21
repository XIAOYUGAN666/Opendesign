import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AssistantShell } from "../assistant/AssistantShell";

vi.mock("@/components/assistant-ui/thread-list", () => ({
  ThreadList: () => <nav aria-label="会话列表" />,
}));

vi.mock("@/assistant/ThreadView", () => ({
  ThreadView: ({ composerToolbar }: { composerToolbar?: React.ReactNode }) => (
    <section aria-label="智能体线程">{composerToolbar}</section>
  ),
}));

describe("AssistantShell", () => {
  it("keeps MCP controls out of the sidebar and passes the toolbar to the thread", () => {
    render(<AssistantShell composerToolbar={<div>MCP 工具</div>} />);

    const sidebar = screen.getByLabelText("历史会话");
    expect(sidebar).toBeInTheDocument();
    expect(screen.getByLabelText("会话列表")).toBeInTheDocument();
    expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();
    expect(screen.getByText("MCP 工具")).toBeInTheDocument();
    expect(within(sidebar).queryByText("MCP 工具")).not.toBeInTheDocument();
  });
});
