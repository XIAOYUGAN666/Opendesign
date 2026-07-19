import { render, screen } from "@testing-library/react";
import { describe, expect, beforeEach, it, vi } from "vitest";
import { useResolvedLangGraphInterrupts } from "@/assistant/interrupts/useResolvedLangGraphInterrupts";

const mocks = vi.hoisted(() => ({
  interrupt: undefined as unknown,
  interrupts: [] as unknown[],
  stream: undefined as unknown,
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterruptState: () => mocks.interrupt,
  useLangChainInterrupts: () => mocks.interrupts,
  useLangChainStream: () => mocks.stream,
}));

function Probe() {
  const interrupts = useResolvedLangGraphInterrupts();
  return <output aria-label="中断">{JSON.stringify(interrupts)}</output>;
}

describe("useResolvedLangGraphInterrupts", () => {
  beforeEach(() => {
    mocks.interrupt = undefined;
    mocks.interrupts = [];
    mocks.stream = undefined;
  });

  it("recovers a pending checkpoint without synthesizing a new interrupt identity", async () => {
    const getState = vi.fn().mockResolvedValue({
      checkpoint: { checkpoint_id: "checkpoint-1" },
      tasks: [
        {
          interrupts: [
            {
              id: "interrupt-1",
              ns: ["agent", "tools"],
              value: { action_requests: [] },
            },
          ],
        },
      ],
    });
    mocks.stream = {
      client: { threads: { getState } },
      isLoading: false,
      threadId: "thread-1",
    };

    render(<Probe />);

    await screen.findByText(/checkpoint-1/);
    expect(getState).toHaveBeenCalledWith("thread-1");
    expect(screen.getByLabelText("中断")).toHaveTextContent(
      '"id":"interrupt-1"',
    );
    expect(screen.getByLabelText("中断")).toHaveTextContent(
      '"namespace":["agent","tools"]',
    );
  });
});
