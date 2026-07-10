import { render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { ThreadView } from "../assistant/ThreadView";

vi.mock("@/components/assistant-ui/thread", () => ({
  Thread: ({
    composerModelSelector,
  }: {
    composerModelSelector?: ReactNode;
  }) => <div aria-label="assistant-ui thread">{composerModelSelector}</div>,
}));

vi.mock("../assistant/ThreadModelSelector", () => ({
  ThreadModelSelector: () => <div aria-label="模型选择" />,
}));

vi.mock("../assistant/interrupts/LangChainInterruptPanel", () => ({
  LangChainInterruptPanel: () => <div aria-label="LangChain 中断确认" />,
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
    expect(screen.getByLabelText("LangChain 中断确认")).toBeInTheDocument();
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
});
