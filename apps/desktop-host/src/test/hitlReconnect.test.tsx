import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GovernanceApprovalPanel } from "../assistant/interrupts/GovernanceApprovalPanel";
import {
  useLangGraphInterruptState,
  useLangGraphSendCommand,
} from "@assistant-ui/react-langgraph";

vi.mock("@assistant-ui/react-langgraph", () => ({
  useLangGraphInterruptState: vi.fn(),
  useLangGraphSendCommand: vi.fn(),
}));

const pendingInterrupt = {
  value: {
    version: 1,
    interruptId: "interrupt-001",
    threadId: "thread-001",
    runId: "run-001",
    toolCallId: "call-001",
    toolName: "software_update",
    capabilityId: "software_write",
    providerId: "software",
    action: "update",
    risks: ["write"],
    policyId: "engineering-software-write",
    policyVersion: 1,
    allowedDecisions: ["approve", "reject"],
    requireReason: "Review before changing external software state.",
    arguments: { value: 1 },
    runtimeRevision: 3,
    display: {
      title: "Approve software update",
      description: "Review update arguments.",
    },
  },
};

describe("governed HITL reconnect", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useLangGraphSendCommand).mockReturnValue(vi.fn().mockResolvedValue(undefined));
  });

  it("redisplays pending interrupts after reconnect and hides them after resume", async () => {
    const user = userEvent.setup();
    const sendCommand = vi.fn().mockResolvedValue(undefined);
    vi.mocked(useLangGraphSendCommand).mockReturnValue(sendCommand);
    vi.mocked(useLangGraphInterruptState).mockReturnValue(pendingInterrupt);

    const { rerender } = render(<GovernanceApprovalPanel />);

    expect(screen.getByText("Approve software update")).toBeInTheDocument();

    rerender(<GovernanceApprovalPanel />);
    expect(screen.getByText("Approve software update")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "批准" }));
    await user.click(screen.getByRole("button", { name: "提交决定" }));

    expect(sendCommand).toHaveBeenCalledWith({
      resume: {
        decisions: [{ type: "approve" }],
        runtimeRevision: 3,
      },
    });

    vi.mocked(useLangGraphInterruptState).mockReturnValue(undefined);
    rerender(<GovernanceApprovalPanel />);

    expect(screen.queryByText("Approve software update")).not.toBeInTheDocument();
  });
});
