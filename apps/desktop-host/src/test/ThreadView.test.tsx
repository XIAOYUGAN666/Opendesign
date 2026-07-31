import { readFileSync } from "node:fs";
import { render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { ThreadView } from "../assistant/ThreadView";

vi.mock("@/components/assistant-ui/thread", () => ({
  Thread: ({
    approvalDock,
    composerModelSelector,
  }: {
    approvalDock?: ReactNode;
    composerModelSelector?: ReactNode;
  }) => <div aria-label="assistant-ui thread">{approvalDock}{composerModelSelector}</div>,
}));

vi.mock("../assistant/ThreadModelSelector", () => ({
  ThreadModelSelector: () => <div aria-label="模型选择" />,
}));

vi.mock("../assistant/approval/ApprovalDock", () => ({
  ApprovalDock: () => <div aria-label="工具审批 Dock" />,
}));

vi.mock("../assistant/interrupts/LangGraphRunConfigProvider", () => ({
  LangGraphRunConfigProvider: ({ children }: { children: ReactNode }) => (
    <>{children}</>
  ),
}));

describe("ThreadView", () => {
  it("renders the model selector inside the assistant-ui thread composer", () => {
    render(<ThreadView />);

    const thread = screen.getByLabelText("assistant-ui thread");

    expect(within(thread).getByLabelText("模型选择")).toBeInTheDocument();
    expect(within(thread).getByLabelText("工具审批 Dock")).toBeInTheDocument();
    expect(document.querySelector("header")).not.toBeInTheDocument();
  });

  it("fills the available chat workspace width", () => {
    const { container } = render(<ThreadView />);

    expect(container.firstElementChild).toHaveClass(
      "flex-1",
      "min-w-0",
      "w-full",
    );
  });

  it("keeps the first-send gate on both composer submit paths", () => {
    const source = readFileSync("src/components/assistant-ui/thread.tsx", "utf8");

    expect(source).toContain("function useFirstSendGate()");
    expect(source).toContain("onSubmit={intercept}");
    expect(source).toContain("onClick={onSend}");
  });
});
