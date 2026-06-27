import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LangChainInterruptPanel } from "../assistant/interrupts/LangChainInterruptPanel";

const mocks = vi.hoisted(() => ({
  interruptState: undefined as { value: unknown } | undefined,
  submit: vi.fn(),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterruptState: () => mocks.interruptState,
  useLangChainSubmit: () => mocks.submit,
}));

describe("LangChain HITL reconnect", () => {
  beforeEach(() => {
    mocks.interruptState = undefined;
    mocks.submit.mockReset();
  });

  it("redisplays pending interrupts after reconnect and hides them after resume", async () => {
    const user = userEvent.setup();
    mocks.interruptState = {
      value: { reason: "missing_mcp_server", server: "dlubal-rfem" },
    };

    const { rerender } = render(<LangChainInterruptPanel />);

    expect(screen.getByText("需要确认")).toBeInTheDocument();
    expect(screen.getByText(/missing_mcp_server/)).toBeInTheDocument();

    rerender(<LangChainInterruptPanel />);
    expect(screen.getByText("需要确认")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "继续" }));

    expect(mocks.submit).toHaveBeenCalledWith(null, {
      command: { resume: { decision: "approve" } },
    });

    mocks.interruptState = undefined;
    rerender(<LangChainInterruptPanel />);

    expect(screen.queryByText("需要确认")).not.toBeInTheDocument();
  });
});
