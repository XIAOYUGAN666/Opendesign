import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";

jest.mock("@assistant-ui/react", () => ({
  useScrollLock: () => jest.fn(),
  useToolCallElapsed: () => undefined,
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({ thread: { isRunning: false } }),
}));
const mockSubagents = new Map<string, unknown>();
let mockStream: unknown;
const mockUseMessages = jest.fn((stream?: unknown, target?: unknown) => {
  void stream;
  void target;
  return [];
});
const mockUseToolCalls = jest.fn((stream?: unknown, target?: unknown) => {
  void stream;
  void target;
  return [];
});
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainSubagents: () => mockSubagents,
  useLangChainStream: () => mockStream,
  useLangChainInterrupts: () => [],
}));
jest.mock("@langchain/react", () => ({
  useMessages: (stream: unknown, target: unknown) =>
    mockUseMessages(stream, target),
  useToolCalls: (stream: unknown, target: unknown) =>
    mockUseToolCalls(stream, target),
}));

import {
  WorkspaceToolCallPresentation,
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

describe("WorkspaceToolCallPresentation", () => {
  beforeEach(() => {
    mockSubagents.clear();
    mockStream = undefined;
    mockUseMessages.mockClear();
    mockUseToolCalls.mockClear();
  });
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
    render(<WorkspaceToolCallPresentation {...part()} />);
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
    render(<WorkspaceToolCallPresentation {...props} />);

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
    render(<WorkspaceToolCallPresentation {...part({ isError: true })} />);
    expect(screen.getByText(/工具调用失败/)).toBeInTheDocument();
    expect(screen.queryByText("已调用工具")).not.toBeInTheDocument();
  });

  it("places only a validated knowledge task in the subagent card", () => {
    render(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: {
            description: "Question",
            subagent_type: "knowledge-researcher",
          },
        })}
      />,
    );
    expect(screen.getByText("知识库研究员 · 子代理")).toBeInTheDocument();
    expect(screen.queryByText("已调用工具")).not.toBeInTheDocument();
  });

  it("rehydrates a completed knowledge task without a live discovery snapshot", () => {
    render(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: {
            description: "Question",
            subagent_type: "knowledge-researcher",
          },
          status: { type: "complete" },
        })}
      />,
    );
    expect(screen.getByText("知识库研究员 · 子代理")).toBeInTheDocument();
    expect(screen.getByText("已完成")).toBeInTheDocument();
    expect(screen.queryByText("正在启动")).not.toBeInTheDocument();
  });

  it("shows a cancelled knowledge task as a stopped subagent, not a generic tool", () => {
    render(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: {
            description: "Question",
            subagent_type: "knowledge-researcher",
          },
          status: { type: "incomplete", reason: "cancelled" },
        })}
      />,
    );
    expect(screen.getByText("知识库研究员 · 子代理")).toBeInTheDocument();
    expect(screen.getByText("已停止")).toBeInTheDocument();
    expect(screen.queryByText("工具调用已取消")).not.toBeInTheDocument();
  });

  it("treats an unmatched pending task after stop as stopped, not an approval", () => {
    render(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: {
            description: "Question",
            subagent_type: "knowledge-researcher",
          },
          status: { type: "requires-action", reason: "interrupt" },
        })}
      />,
    );
    expect(screen.getByText("知识库研究员 · 子代理")).toBeInTheDocument();
    expect(screen.getByText("已停止")).toBeInTheDocument();
    expect(screen.queryByText("工具等待审批")).not.toBeInTheDocument();
  });

  it("uses the official scoped child views for the matching task id", () => {
    const snapshot = {
      id: "call-1",
      name: "knowledge-researcher",
      parentId: null,
      namespace: ["task:call-1"],
      status: "running",
      startedAt: new Date(),
      completedAt: null,
    };
    mockSubagents.set("namespace-key", snapshot);
    mockStream = { marker: "existing-stream" };
    render(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: {
            description: "Question",
            subagent_type: "knowledge-researcher",
          },
        })}
      />,
    );
    expect(mockUseMessages).toHaveBeenCalledWith(mockStream, snapshot);
    expect(mockUseToolCalls).toHaveBeenCalledWith(mockStream, snapshot);
  });

  it("keeps other or malformed tasks on the existing safe tool path", () => {
    const { rerender } = render(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: { subagent_type: "other", description: "Question" },
        })}
      />,
    );
    expect(screen.getByText("已调用工具")).toBeInTheDocument();
    rerender(
      <WorkspaceToolCallPresentation
        {...part({
          toolName: "task",
          args: { subagent_type: "knowledge-researcher" },
        })}
      />,
    );
    expect(screen.queryByText("知识库研究员 · 子代理")).not.toBeInTheDocument();
  });
});
