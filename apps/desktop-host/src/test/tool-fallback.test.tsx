import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { describe, expect, it, vi } from "vitest";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";

vi.mock("@assistant-ui/react", () => ({
  useScrollLock: () => () => undefined,
  useToolCallElapsed: () => 1500,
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
});
