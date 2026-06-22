import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  buildDeepAgentDecisionPayload,
  DeepAgentApprovalPanel,
} from "../assistant/interrupts/DeepAgentApprovalPanel";
import {
  useLangGraphInterruptState,
  useLangGraphSendCommand,
} from "@assistant-ui/react-langgraph";

vi.mock("@assistant-ui/react-langgraph", () => ({
  useLangGraphInterruptState: vi.fn(),
  useLangGraphSendCommand: vi.fn(),
}));

const interrupt = {
  value: {
    action_requests: [
      {
        name: "dlubal_rfem_run_calculation",
        args: { model: "active" },
        description: "确认运行 RFEM 计算",
      },
      {
        name: "dlubal_rfem_run_rfem_script",
        args: { script: "<redacted>" },
        description: "确认执行 RFEM 脚本",
      },
    ],
    review_configs: [
      {
        action_name: "dlubal_rfem_run_calculation",
        allowed_decisions: ["approve", "reject"],
      },
      {
        action_name: "dlubal_rfem_run_rfem_script",
        allowed_decisions: ["approve", "reject"],
      },
    ],
  },
};

describe("DeepAgentApprovalPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useLangGraphInterruptState).mockReturnValue(interrupt);
    vi.mocked(useLangGraphSendCommand).mockReturnValue(vi.fn().mockResolvedValue(undefined));
  });

  it("builds Deep Agents decision payloads in action request order", () => {
    expect(
      buildDeepAgentDecisionPayload([
        { type: "approve" },
        { type: "reject", message: "用户拒绝执行" },
      ]),
    ).toEqual({
      decisions: [
        { type: "approve" },
        { type: "reject", message: "用户拒绝执行" },
      ],
    });
  });

  it("renders one approval row per action request and sends ordered decisions", async () => {
    const user = userEvent.setup();
    const sendCommand = vi.fn().mockResolvedValue(undefined);
    vi.mocked(useLangGraphSendCommand).mockReturnValue(sendCommand);

    render(<DeepAgentApprovalPanel />);

    expect(screen.getByText("确认运行 RFEM 计算")).toBeInTheDocument();
    expect(screen.getByText("确认执行 RFEM 脚本")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "批准 dlubal_rfem_run_calculation" }));
    await user.click(screen.getByRole("button", { name: "拒绝 dlubal_rfem_run_rfem_script" }));
    await user.click(screen.getByRole("button", { name: "提交决定" }));

    expect(sendCommand).toHaveBeenCalledWith({
      resume: {
        decisions: [
          { type: "approve" },
          { type: "reject", message: "用户拒绝执行 dlubal_rfem_run_rfem_script" },
        ],
      },
    });
  });

  it("disables approval actions while sending", async () => {
    const user = userEvent.setup();
    let resolveSend!: () => void;
    vi.mocked(useLangGraphSendCommand).mockReturnValue(
      vi.fn(
        () =>
          new Promise<void>((resolve) => {
            resolveSend = resolve;
          }),
      ),
    );

    render(<DeepAgentApprovalPanel />);

    await user.click(screen.getByRole("button", { name: "批准 dlubal_rfem_run_calculation" }));
    await user.click(screen.getByRole("button", { name: "批准 dlubal_rfem_run_rfem_script" }));
    await user.click(screen.getByRole("button", { name: "提交决定" }));

    expect(screen.getByRole("button", { name: "提交中" })).toBeDisabled();
    resolveSend();
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "提交决定" })).not.toBeDisabled();
    });
  });

  it("does not render an approval panel for start_rfem", () => {
    vi.mocked(useLangGraphInterruptState).mockReturnValue({
      value: {
        action_requests: [{ name: "dlubal_rfem_start_rfem", args: {} }],
        review_configs: [
          {
            action_name: "dlubal_rfem_start_rfem",
            allowed_decisions: ["approve", "reject"],
          },
        ],
      },
    });

    render(<DeepAgentApprovalPanel />);

    expect(screen.queryByText("工具审批")).not.toBeInTheDocument();
  });
});
