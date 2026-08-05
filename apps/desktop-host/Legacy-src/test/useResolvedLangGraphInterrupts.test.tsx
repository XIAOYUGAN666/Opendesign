import { render, screen } from "@testing-library/react";
import { describe, expect, beforeEach, it, vi } from "vitest";
import {
  useResolvedLangGraphInterruptState,
  useResolvedLangGraphInterrupts,
} from "@/assistant/interrupts/useResolvedLangGraphInterrupts";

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

function RecoveryProbe() {
  const { recoveryError } = useResolvedLangGraphInterruptState();
  return <output aria-label="恢复错误">{recoveryError ?? ""}</output>;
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

  it("does not recover through Agent Server until react-langchain provides a stream thread id", () => {
    const getState = vi.fn();
    mocks.stream = {
      client: { threads: { getState } },
      isLoading: false,
      threadId: undefined,
    };

    render(<Probe />);

    expect(getState).not.toHaveBeenCalled();
    expect(screen.getByLabelText("中断")).toHaveTextContent("[]");
  });

  it("surfaces a recovery error instead of fabricating an approval card", async () => {
    mocks.stream = {
      client: { threads: { getState: vi.fn().mockRejectedValue(new Error("offline")) } },
      isLoading: false,
      threadId: "thread-1",
    };

    render(<RecoveryProbe />);

    expect(await screen.findByText("无法恢复待审批状态。请刷新任务后重试。")).toBeInTheDocument();
  });
});
