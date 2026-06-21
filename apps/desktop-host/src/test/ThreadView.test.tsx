import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ThreadView } from "../assistant/ThreadView";

vi.mock("@/components/assistant-ui/thread", () => ({
  Thread: () => <div aria-label="assistant-ui thread" />,
}));

vi.mock("../assistant/ThreadModelSelector", () => ({
  ThreadModelSelector: () => <div aria-label="模型选择" />,
}));

vi.mock("../assistant/interrupts/DeepAgentApprovalPanel", () => ({
  DeepAgentApprovalPanel: () => <div aria-label="Deep Agents 审批" />,
}));

describe("ThreadView", () => {
  it("uses the assistant-ui registry Thread with a model selector header", () => {
    render(<ThreadView />);

    expect(screen.getByLabelText("模型选择")).toBeInTheDocument();
    expect(screen.getByLabelText("Deep Agents 审批")).toBeInTheDocument();
    expect(screen.getByLabelText("assistant-ui thread")).toBeInTheDocument();
  });
});
