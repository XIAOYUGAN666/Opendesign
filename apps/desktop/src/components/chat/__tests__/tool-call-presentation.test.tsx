import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";

jest.mock("@assistant-ui/react", () => ({
  useScrollLock: () => jest.fn(),
  useToolCallElapsed: () => undefined,
}));

import {
  ProjectToolCallPresentation,
  toDisplayText,
} from "@/components/chat/tool-call-presentation";

function part(
  overrides: Partial<ToolCallMessagePartProps> = {},
): ToolCallMessagePartProps {
  return {
    type: "tool-call",
    toolCallId: "call-1",
    toolName: "search",
    args: { ignored: true },
    argsText: "exact request",
    result: "result",
    status: { type: "complete" },
    addResult: jest.fn(),
    resume: jest.fn(),
    respondToApproval: jest.fn(),
    ...overrides,
  };
}

describe("ProjectToolCallPresentation", () => {
  it.each([
    [false, "false"],
    [0, "0"],
    ["", ""],
    [null, "null"],
    [{ ok: true }, '{\n  "ok": true\n}'],
  ])("preserves displayable result %#", (value, expected) => {
    expect(toDisplayText(value, "complete")).toBe(expected);
  });

  it("handles unavailable and circular results without throwing", () => {
    expect(toDisplayText(undefined, "running")).toBe("工具仍在运行");
    expect(toDisplayText(undefined, "complete")).toBe("工具未返回可展示结果");
    const circular: Record<string, unknown> = {};
    circular.self = circular;
    expect(toDisplayText(circular, "complete")).toBe("工具结果无法展示");
  });

  it("uses the official normal disclosure with exact request text", async () => {
    const user = userEvent.setup();
    render(<ProjectToolCallPresentation {...part()} />);
    await user.click(screen.getByRole("button"));
    expect(screen.getByText("exact request")).toBeInTheDocument();
    expect(screen.getByText("result")).toBeInTheDocument();
    expect(screen.getByText("已调用工具")).toBeInTheDocument();
  });

  it("renders approval as a read-only open disclosure and never submits", async () => {
    const user = userEvent.setup();
    const props = part({
      status: { type: "requires-action", reason: "interrupt" },
    });
    render(<ProjectToolCallPresentation {...props} />);

    expect(screen.getByText(/工具等待审批/)).toBeInTheDocument();
    expect(
      screen.getByText("正在等待审批，请在审批卡中作出决定。"),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Allow|Deny|允许|拒绝/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button"));
    expect(props.addResult).not.toHaveBeenCalled();
    expect(props.resume).not.toHaveBeenCalled();
    expect(props.respondToApproval).not.toHaveBeenCalled();
  });

  it("lets errors override a complete-looking status", () => {
    render(<ProjectToolCallPresentation {...part({ isError: true })} />);
    expect(screen.getByText(/工具调用失败/)).toBeInTheDocument();
    expect(screen.queryByText("已调用工具")).not.toBeInTheDocument();
  });
});
