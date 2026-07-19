import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, beforeEach, it, vi } from "vitest";
import { ApprovalDock } from "@/assistant/approval/ApprovalDock";

const mocks = vi.hoisted(() => {
  const runtime = {
    drafts: {} as Record<string, unknown>,
    setDraft: vi.fn((key: string, draft: unknown) => {
      runtime.drafts = { ...runtime.drafts, [key]: draft };
    }),
    clearDrafts: vi.fn(),
    setToolPolicy: vi.fn(),
    refresh: vi.fn(),
  };
  return {
    runtime,
    interrupts: [] as unknown[],
    toolCalls: [] as unknown[],
    evaluations: [] as unknown[],
    taskGrants: [] as unknown[],
    recoveryError: undefined as string | undefined,
    catalog: [
      {
        id: "dlubal-rfem",
        connectorInstanceId: "rfem-instance-1",
        name: "Dlubal RFEM",
      },
    ] as unknown[],
    submit: vi.fn(),
    runConfig: { custom: { model: "deepseek:deepseek-v4-flash", approval_mode: "manual" } },
  };
});

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({ composer: { runConfig: mocks.runConfig } }),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: (key: string) =>
    key === "approval_evaluations" ? mocks.evaluations : mocks.taskGrants,
  useLangChainSubmit: () => mocks.submit,
  useLangChainToolCalls: () => mocks.toolCalls,
}));

vi.mock("@/assistant/approval/ApprovalRuntimeProvider", () => ({
  useApprovalRuntime: () => mocks.runtime,
}));

vi.mock("@/mcp/McpServerManagerProvider", () => ({
  useMcpServerManager: () => ({
    catalog: mocks.catalog,
  }),
}));

vi.mock("@/assistant/interrupts/LangGraphRunConfigProvider", () => ({
  useLangGraphResumeRunConfig: (value: unknown) => value,
}));

vi.mock("@/assistant/interrupts/useResolvedLangGraphInterrupts", () => ({
  useResolvedLangGraphInterruptState: () => ({
    interrupts: mocks.interrupts,
    ...(mocks.recoveryError ? { recoveryError: mocks.recoveryError } : {}),
  }),
}));

function humanEvaluation(toolCallId: string, adapterToolName: string, reserved = false) {
  return {
    tool_call_id: toolCallId,
    connector_instance_id: "rfem-instance-1",
    tool_name: "run_rfem_script",
    adapter_tool_name: adapterToolName,
    mode: "manual",
    outcome: "human_required",
    source: "reviewer",
    risk: "write",
    risk_codes: [],
    reason: "requires confirmation",
    reserved_action: reserved,
  };
}

function interrupt(id: string, actions: readonly { name: string; args: Record<string, unknown> }[]) {
  return {
    id,
    value: {
      action_requests: actions,
      review_configs: actions.map((action) => ({
        action_name: action.name,
        allowed_decisions: ["approve", "reject"],
      })),
    },
  };
}

describe("ApprovalDock", () => {
  beforeEach(() => {
    mocks.runtime.drafts = {};
    mocks.runtime.setDraft.mockClear();
    mocks.runtime.clearDrafts.mockClear();
    mocks.runtime.setToolPolicy.mockReset();
    mocks.runtime.setToolPolicy.mockResolvedValue(undefined);
    mocks.runtime.refresh.mockReset();
    mocks.submit.mockReset();
    mocks.submit.mockResolvedValue(undefined);
    mocks.interrupts = [interrupt("interrupt-1", [{ name: "adapter_run", args: { model: "A" } }])];
    mocks.toolCalls = [{ id: "call-1", name: "adapter_run", args: { model: "A" } }];
    mocks.evaluations = [humanEvaluation("call-1", "adapter_run")];
    mocks.taskGrants = [];
    mocks.recoveryError = undefined;
    mocks.catalog = [
      {
        id: "dlubal-rfem",
        connectorInstanceId: "rfem-instance-1",
        name: "Dlubal RFEM",
      },
    ];
  });

  it("submits one complete command for a single card and exposes only four scope actions", async () => {
    render(<ApprovalDock />);

    expect(screen.getByRole("button", { name: "Deny" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Allow once" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Allow for this task" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Allow for all tasks" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /continue/i })).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Allow once" }));

    await waitFor(() => {
      expect(mocks.submit).toHaveBeenCalledWith(null, {
        command: {
          resume: { "interrupt-1": { decisions: [{ type: "approve" }] } },
        },
        multitaskStrategy: "reject",
        config: {
          configurable: {
            model: "deepseek:deepseek-v4-flash",
            approval_mode: "manual",
          },
        },
      });
    });
  });

  it("waits for every stacked card and preserves original action order", async () => {
    mocks.interrupts = [
      interrupt("interrupt-1", [
        { name: "adapter_first", args: { order: 1 } },
        { name: "adapter_second", args: { order: 2 } },
      ]),
    ];
    mocks.toolCalls = [
      { id: "call-1", name: "adapter_first", args: { order: 1 } },
      { id: "call-2", name: "adapter_second", args: { order: 2 } },
    ];
    mocks.evaluations = [
      humanEvaluation("call-1", "adapter_first"),
      humanEvaluation("call-2", "adapter_second"),
    ];

    const view = render(<ApprovalDock />);
    fireEvent.click(screen.getAllByRole("button", { name: "Deny" })[0]);
    expect(mocks.submit).not.toHaveBeenCalled();

    view.rerender(<ApprovalDock />);
    fireEvent.click(screen.getAllByRole("button", { name: "Allow once" })[1]);

    await waitFor(() => {
      expect(mocks.submit).toHaveBeenCalledWith(null, expect.objectContaining({
        command: {
          resume: {
            "interrupt-1": {
              decisions: [{ type: "reject" }, { type: "approve" }],
            },
          },
        },
        multitaskStrategy: "reject",
      }));
    });
  });

  it("persists Allow for all tasks before the one resume and stages task grants in Command.update", async () => {
    const view = render(<ApprovalDock />);
    fireEvent.click(screen.getByRole("button", { name: "Allow for all tasks" }));

    await waitFor(() => {
      expect(mocks.runtime.setToolPolicy).toHaveBeenCalledWith(
        { connectorInstanceId: "rfem-instance-1", toolName: "run_rfem_script" },
        "always_allow",
      );
      expect(mocks.submit).toHaveBeenCalledTimes(1);
    });

    mocks.runtime.drafts = {};
    mocks.submit.mockClear();
    view.rerender(<ApprovalDock />);
    fireEvent.click(screen.getByRole("button", { name: "Allow for this task" }));
    await waitFor(() => {
      expect(mocks.submit).toHaveBeenCalledWith(null, expect.objectContaining({
        command: expect.objectContaining({
          update: {
            task_approval_grants: [
              { connector_instance_id: "rfem-instance-1", tool_name: "run_rfem_script" },
            ],
          },
        }),
      }));
    });
  });

  it("disables task and global scopes for reserved actions", () => {
    mocks.evaluations = [humanEvaluation("call-1", "adapter_run", true)];
    render(<ApprovalDock />);

    expect(screen.getByRole("button", { name: "Deny" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Allow once" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Allow for this task" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Allow for all tasks" })).toBeDisabled();
  });

  it("does not render a resumable card for a missing connector identity", () => {
    mocks.catalog = [];
    render(<ApprovalDock />);

    expect(screen.getByRole("alert")).toHaveTextContent("连接器不可用");
    expect(screen.queryByRole("button", { name: "Allow once" })).toBeNull();
    expect(mocks.submit).not.toHaveBeenCalled();
  });

  it("shows a checkpoint recovery failure without fabricating a card", () => {
    mocks.interrupts = [];
    mocks.toolCalls = [];
    mocks.evaluations = [];
    mocks.recoveryError = "无法恢复待审批状态。请刷新任务后重试。";

    render(<ApprovalDock />);

    expect(screen.getByRole("alert")).toHaveTextContent("无法恢复待审批状态");
    expect(screen.queryByRole("button", { name: "Allow once" })).toBeNull();
  });

  it("refreshes after a resolved-interrupt conflict without offering a blind retry", async () => {
    mocks.submit.mockRejectedValueOnce(new Error("409 already resolved interrupt"));
    render(<ApprovalDock />);

    fireEvent.click(screen.getByRole("button", { name: "Allow once" }));

    expect(
      await screen.findByText("审批状态已变化。已刷新任务；如仍待审批，请明确重试。"),
    ).toBeInTheDocument();
    expect(mocks.runtime.refresh).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
  });
});
