import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { describe, expect, it, vi } from "vitest";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";

const approvalState = vi.hoisted(() => ({
  evaluations: [] as unknown[],
  resolutions: [] as unknown[],
}));

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@assistant-ui/react")>();
  return {
    ...actual,
    useScrollLock: () => () => undefined,
    useToolCallElapsed: () => 1500,
  };
});

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: (key: string) =>
    key === "approval_evaluations"
      ? approvalState.evaluations
      : approvalState.resolutions,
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
  it("shows Auto approval separately from the actual tool result", () => {
    approvalState.evaluations = [
      {
        tool_call_id: "test-tool-call",
        connector_instance_id: "rfem-1",
        tool_name: "run_rfem_script",
        adapter_tool_name: "dlubal_rfem_run_rfem_script",
        mode: "auto",
        outcome: "auto_allow",
        source: "reviewer",
        risk: "write",
        risk_codes: [],
        reason: "allowed",
        reserved_action: false,
      },
    ];
    approvalState.resolutions = [];
    renderToolFallback({
      toolName: "dlubal_rfem_run_rfem_script",
      argsText: "{}",
      status: { type: "running" },
    });

    expect(screen.getByText("Auto approved · run_rfem_script")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Used tool:\s*run_rfem_script/ })).toBeInTheDocument();
  });

  it("shows running tool state with elapsed time", () => {
    approvalState.evaluations = [];
    approvalState.resolutions = [];
    renderToolFallback({ toolName: "read_context_status", argsText: "{}", status: { type: "running" } });
    expect(screen.getByRole("button", { name: /Used tool:\s*read_context_status/ })).toBeTruthy();
    expect(screen.getByText("1.5s")).toBeTruthy();
  });

  it("shows completed tool results after expanding", async () => {
    approvalState.evaluations = [];
    approvalState.resolutions = [];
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

  it("renders a pending tool as display-only history with no approval controls", () => {
    approvalState.evaluations = [];
    approvalState.resolutions = [];
    const respondToApproval = vi.fn();
    renderToolFallback({
      toolName: "dlubal_rfem_run_rfem_script",
      argsText: '{"code":"create model"}',
      status: { type: "requires-action", reason: "interrupt" },
      respondToApproval,
    });

    expect(screen.queryByRole("button", { name: "Allow" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Deny" })).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(respondToApproval).not.toHaveBeenCalled();
  });
});
