import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  buildGovernanceResumeCommand,
  GovernanceApprovalPanel,
  parseGovernanceInterruptPayload,
} from "../assistant/interrupts/GovernanceApprovalPanel";
import {
  useLangGraphInterruptState,
  useLangGraphSendCommand,
} from "@assistant-ui/react-langgraph";

vi.mock("@assistant-ui/react-langgraph", () => ({
  useLangGraphInterruptState: vi.fn(),
  useLangGraphSendCommand: vi.fn(),
}));

const payload = {
  version: 1,
  interruptId: "interrupt-001",
  threadId: "thread-001",
  runId: "run-001",
  toolCallId: "call-001",
  toolName: "structural_create",
  capabilityId: "structural_modeling",
  providerId: "generic-structural-provider",
  action: "update",
  risks: ["write"],
  policyId: "engineering-software-write",
  policyVersion: 1,
  allowedDecisions: ["approve", "edit", "reject", "respond"],
  requireReason: "Review before changing external software state.",
  arguments: { value: 1 },
  argsSummary: "Create a structural model object.",
  assumptions: ["No calculation will be run."],
  riskLevel: "medium",
  runtimeRevision: 3,
  display: {
    title: "Approve software update",
    description: "Review update arguments.",
  },
};

describe("GovernanceApprovalPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useLangGraphInterruptState).mockReturnValue({ value: payload });
    vi.mocked(useLangGraphSendCommand).mockReturnValue(vi.fn().mockResolvedValue(undefined));
  });

  it("parses standard governance interrupt payloads", () => {
    expect(parseGovernanceInterruptPayload(payload)?.toolName).toBe(
      "structural_create",
    );
    expect(parseGovernanceInterruptPayload({ ...payload, allowedDecisions: ["approve"] }))
      .toMatchObject({ allowedDecisions: ["approve"] });
    expect(parseGovernanceInterruptPayload({ ...payload, runtimeRevision: -1 })).toBeNull();
  });

  it("builds standard LangGraph resume commands with runtime revision", () => {
    expect(
      buildGovernanceResumeCommand(payload, { type: "approve" }),
    ).toEqual({
      resume: {
        decisions: [{ type: "approve" }],
        runtimeRevision: 3,
      },
    });
  });

  it("renders all allowed decisions without RFEM tool-name exceptions", () => {
    render(<GovernanceApprovalPanel />);

    expect(screen.getByText("Approve software update")).toBeInTheDocument();
    expect(screen.getByText("Create a structural model object.")).toBeInTheDocument();
    expect(screen.getByText("No calculation will be run.")).toBeInTheDocument();
    expect(screen.getByText("write")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "批准" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "编辑参数" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "拒绝" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "回复" })).toBeInTheDocument();
  });

  it("sends approve decisions through command resume", async () => {
    const user = userEvent.setup();
    const sendCommand = vi.fn().mockResolvedValue(undefined);
    vi.mocked(useLangGraphSendCommand).mockReturnValue(sendCommand);

    render(<GovernanceApprovalPanel />);

    await user.click(screen.getByRole("button", { name: "批准" }));
    await user.click(screen.getByRole("button", { name: "提交决定" }));

    expect(sendCommand).toHaveBeenCalledWith({
      resume: {
        decisions: [{ type: "approve" }],
        runtimeRevision: 3,
      },
    });
  });

  it("sends edited args without changing the tool name", async () => {
    const user = userEvent.setup();
    const sendCommand = vi.fn().mockResolvedValue(undefined);
    vi.mocked(useLangGraphSendCommand).mockReturnValue(sendCommand);

    render(<GovernanceApprovalPanel />);

    await user.click(screen.getByRole("button", { name: "编辑参数" }));
    fireEvent.change(screen.getByLabelText("编辑后的参数 JSON"), {
      target: { value: '{"value":2}' },
    });
    await user.click(screen.getByRole("button", { name: "提交决定" }));

    expect(sendCommand).toHaveBeenCalledWith({
      resume: {
        decisions: [
          {
            type: "edit",
            edited_action: {
              name: "structural_create",
              args: { value: 2 },
            },
          },
        ],
        runtimeRevision: 3,
      },
    });
  });

  it("does not send resume commands for invalid payloads", async () => {
    const user = userEvent.setup();
    const sendCommand = vi.fn().mockResolvedValue(undefined);
    vi.mocked(useLangGraphInterruptState).mockReturnValue({
      value: { ...payload, runtimeRevision: -1 },
    });
    vi.mocked(useLangGraphSendCommand).mockReturnValue(sendCommand);

    render(<GovernanceApprovalPanel />);

    expect(screen.getByText("审批请求格式无效")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "提交决定" })).not.toBeInTheDocument();

    await waitFor(() => {
      expect(sendCommand).not.toHaveBeenCalled();
    });
    await user.keyboard("{Enter}");
    expect(sendCommand).not.toHaveBeenCalled();
  });
});
