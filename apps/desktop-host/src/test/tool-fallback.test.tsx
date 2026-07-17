import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";

const mocks = vi.hoisted(() => ({
  langGraphInterrupt: undefined as unknown,
  langGraphInterrupts: [] as unknown[],
  respond: vi.fn(),
  runConfig: {
    custom: {
      model: "openai:gpt-5.4-nano-2026-03-17",
      reasoning_effort: "medium",
      web_search_enabled: true,
      user_time_zone: "Asia/Shanghai",
    },
  },
}));

vi.mock("@assistant-ui/react", () => ({
  useScrollLock: () => () => undefined,
  useToolCallElapsed: () => 1500,
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      composer: { runConfig: mocks.runConfig },
      threads: { mainThreadId: "thread-1" },
    }),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterruptState: () => mocks.langGraphInterrupt,
  useLangChainInterrupts: () => mocks.langGraphInterrupts,
  useLangChainRespond: () => mocks.respond,
}));

function renderToolFallback(
  overrides: Partial<ToolCallMessagePartProps> &
    Pick<ToolCallMessagePartProps, "toolName" | "argsText" | "status">,
) {
  const props: ToolCallMessagePartProps = {
    type: "tool-call",
    toolCallId: "test-tool-call",
    args: {},
    addResult: vi.fn(),
    resume: vi.fn(),
    respondToApproval: vi.fn(),
    ...overrides,
  };

  return render(<ToolFallback {...props} />);
}

describe("ToolFallback", () => {
  beforeEach(() => {
    mocks.langGraphInterrupt = undefined;
    mocks.langGraphInterrupts = [];
    mocks.respond.mockReset();
  });

  it("shows running tool state with elapsed time", () => {
    renderToolFallback({
      toolName: "read_context_status",
      argsText: "{}",
      status: { type: "running" },
    });

    expect(
      screen.getByRole("button", { name: /Used tool:\s*read_context_status/ }),
    ).toBeTruthy();
    expect(screen.getByText("1.5s")).toBeTruthy();
  });

  it("shows completed tool results after expanding", async () => {
    const user = userEvent.setup();
    renderToolFallback({
      toolName: "write_todos",
      argsText: '{"items":[]}',
      result: { ok: true },
      status: { type: "complete" },
    });

    await user.click(screen.getByRole("button"));

    expect(screen.getByText("Result:")).toBeTruthy();
    expect(screen.getByText(/"ok": true/)).toBeTruthy();
  });

  it("shows incomplete tool errors after expanding", async () => {
    const user = userEvent.setup();
    renderToolFallback({
      toolName: "dlubal_rfem_run_rfem_script",
      argsText: '{"script":"raise RuntimeError(\\"RFEM failed\\")"}',
      status: { type: "incomplete", reason: "error", error: "RFEM failed" },
    });

    await user.click(screen.getByRole("button"));

    expect(screen.getByText("Error:")).toBeTruthy();
    expect(screen.getByText("RFEM failed")).toBeTruthy();
  });

  it("opens requires-action approvals and resumes with a user decision", async () => {
    const user = userEvent.setup();
    const resume = vi.fn();
    renderToolFallback({
      toolName: "dlubal_rfem_mutation",
      argsText: '{"dangerous":true}',
      status: { type: "requires-action", reason: "interrupt" },
      interrupt: { type: "human", payload: { reason: "approval_required" } },
      resume,
    });

    expect(screen.getByRole("button", { name: "Allow" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Deny" })).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Allow" }));

    expect(resume).toHaveBeenCalledWith({ approved: true });
  });

  it("submits LangGraph HITL approve decisions with current run config", async () => {
    const user = userEvent.setup();
    const addResult = vi.fn();
    mocks.langGraphInterrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [
            {
              name: "dlubal_rfem_run_rfem_script",
              args: { code: "create model" },
              description: "Run RFEM script",
            },
          ],
          review_configs: [
            {
              action_name: "dlubal_rfem_run_rfem_script",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
    ];

    renderToolFallback({
      addResult,
      toolName: "dlubal_rfem_run_rfem_script",
      args: { code: "create model" },
      argsText: '{"code":"create model"}',
      status: { type: "requires-action", reason: "interrupt" },
    });

    await user.click(screen.getByRole("button", { name: "Allow" }));

    expect(mocks.respond).toHaveBeenCalledWith(
      { decisions: [{ type: "approve" }] },
      {
        interruptId: "interrupt-1",
        config: {
          configurable: {
            model: "openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort: "medium",
            web_search_enabled: true,
            user_time_zone: "Asia/Shanghai",
          },
        },
      },
    );
    expect(addResult).not.toHaveBeenCalled();
  });

  it("submits LangGraph HITL edit decisions with edited JSON args", async () => {
    const user = userEvent.setup();
    mocks.langGraphInterrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [
            {
              name: "dlubal_rfem_run_rfem_script",
              args: { code: "original" },
            },
          ],
          review_configs: [
            {
              action_name: "dlubal_rfem_run_rfem_script",
              allowed_decisions: ["approve", "edit", "reject"],
            },
          ],
        },
      },
    ];

    renderToolFallback({
      toolName: "dlubal_rfem_run_rfem_script",
      args: { code: "original" },
      argsText: '{"code":"original"}',
      status: { type: "requires-action", reason: "interrupt" },
    });

    fireEvent.change(screen.getByLabelText("Edited tool arguments"), {
      target: { value: '{"code":"edited"}' },
    });
    await user.click(screen.getByRole("button", { name: "Submit edited args" }));

    expect(mocks.respond).toHaveBeenCalledWith(
      {
        decisions: [
          {
            type: "edit",
            edited_action: {
              name: "dlubal_rfem_run_rfem_script",
              args: { code: "edited" },
            },
          },
        ],
      },
      expect.objectContaining({ interruptId: "interrupt-1" }),
    );
  });

  it("submits LangGraph HITL respond decisions with a message", async () => {
    const user = userEvent.setup();
    mocks.langGraphInterrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [{ name: "ask_user", args: { prompt: "Confirm?" } }],
          review_configs: [
            {
              action_name: "ask_user",
              allowed_decisions: ["respond"],
            },
          ],
        },
      },
    ];

    renderToolFallback({
      toolName: "ask_user",
      args: { prompt: "Confirm?" },
      argsText: '{"prompt":"Confirm?"}',
      status: { type: "requires-action", reason: "interrupt" },
    });

    fireEvent.change(screen.getByLabelText("Tool response message"), {
      target: { value: "Use the existing model." },
    });
    await user.click(screen.getByRole("button", { name: "Submit response" }));

    expect(mocks.respond).toHaveBeenCalledWith(
      { decisions: [{ type: "respond", message: "Use the existing model." }] },
      expect.objectContaining({ interruptId: "interrupt-1" }),
    );
  });

  it("does not show approval controls for a pending tool call without an approval primitive", () => {
    renderToolFallback({
      toolName: "dlubal_rfem_run_rfem_script",
      argsText: '{"code":"create model"}',
      status: { type: "requires-action", reason: "tool-calls" },
    });

    expect(screen.queryByRole("button", { name: "Allow" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Deny" })).toBeNull();
    expect(mocks.respond).not.toHaveBeenCalled();
  });

  it("does not render an inline approval when same-name interrupts cannot be matched uniquely", () => {
    const addResult = vi.fn();
    mocks.langGraphInterrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [{ name: "dlubal_rfem_run_rfem_script", args: { code: "a" } }],
          review_configs: [
            {
              action_name: "dlubal_rfem_run_rfem_script",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
      {
        id: "interrupt-2",
        value: {
          action_requests: [{ name: "dlubal_rfem_run_rfem_script", args: { code: "b" } }],
          review_configs: [
            {
              action_name: "dlubal_rfem_run_rfem_script",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
    ];

    renderToolFallback({
      addResult,
      toolName: "dlubal_rfem_run_rfem_script",
      args: { code: "c" },
      argsText: '{"code":"c"}',
      status: { type: "requires-action", reason: "interrupt" },
    });

    expect(screen.queryByRole("button", { name: "Allow" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Deny" })).toBeNull();
    expect(addResult).not.toHaveBeenCalled();
    expect(mocks.respond).not.toHaveBeenCalled();
  });
});
