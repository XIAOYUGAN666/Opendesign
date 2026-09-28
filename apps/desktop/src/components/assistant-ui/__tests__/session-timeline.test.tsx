import { render, screen, fireEvent } from "@testing-library/react";

let mockState: {
  message: {
    parts: any[];
    status: { type: "running" | "complete" | "incomplete" | "requires-action" };
  };
} = {
  message: {
    parts: [],
    status: { type: "complete" },
  },
};

let mockTiming: { totalStreamTime?: number } | undefined = undefined;

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (s: typeof mockState) => any) => selector(mockState),
  useMessageTiming: () => mockTiming,
}));

import { SessionTimeline } from "@/components/assistant-ui/session-timeline";

describe("SessionTimeline", () => {
  beforeEach(() => {
    mockTiming = undefined;
    mockState = {
      message: {
        parts: [],
        status: { type: "complete" },
      },
    };
  });

  it("returns null when message has only single final text and no process", () => {
    mockState.message = {
      parts: [{ type: "text", text: "你好，请问有什么可以帮您？" }],
      status: { type: "complete" },
    };

    const { container } = render(<SessionTimeline />);
    expect(container.firstChild).toBeNull();
  });

  it("renders ToolTimeline with duration timing, right-aligned chevron, and allows expanding steps", () => {
    mockTiming = { totalStreamTime: 4_000 };
    mockState.message = {
      parts: [
        { type: "reasoning", text: "这是详细的思考过程推演", status: { type: "complete" } },
        {
          type: "tool-call",
          toolName: "get_workspace_summary",
          args: { workspaceId: "p-123" },
          result: { name: "OpenDesign" },
          status: { type: "complete" },
          toolCallId: "call-1",
        },
        { type: "text", text: "这是最终回答" },
      ],
      status: { type: "complete" },
    };

    render(<SessionTimeline />);

    // Outer resting label when complete displays "用时 Xs"
    expect(screen.getAllByText("用时 4s")[0]).toBeInTheDocument();

    // Expand the outer timeline
    const mainTrigger = screen.getAllByText("用时 4s")[0];
    fireEvent.click(mainTrigger);

    // Both reasoning (深度思考) and tool-call (运行) are visible
    expect(screen.getByText("深度思考")).toBeInTheDocument();
    expect(screen.getAllByText("运行").length).toBeGreaterThan(0);
    expect(screen.getByText("get_workspace_summary")).toBeInTheDocument();

    // Click on the tool call to expand request and result
    const toolTrigger = screen.getByRole("button", { name: /get_workspace_summary/u });
    fireEvent.click(toolTrigger);

    expect(screen.getByText("Request")).toBeInTheDocument();
    expect(screen.getByText("Result")).toBeInTheDocument();
    expect(screen.getByText(/"workspaceId": "p-123"/)).toBeInTheDocument();
    expect(screen.getByText(/"name": "OpenDesign"/)).toBeInTheDocument();

    // Click on the reasoning step to expand thinking content
    const reasoningTrigger = screen.getByRole("button", { name: /深度思考/u });
    fireEvent.click(reasoningTrigger);

    expect(screen.getByText("这是详细的思考过程推演")).toBeInTheDocument();
  });

  it("classifies tool verbs into 读取, Pwsh, 搜索, 编辑, 运行", () => {
    mockTiming = { totalStreamTime: 12_000 };
    mockState.message = {
      parts: [
        { type: "tool-call", toolName: "read_file", status: { type: "complete" }, toolCallId: "c1" },
        { type: "tool-call", toolName: "run_command", status: { type: "complete" }, toolCallId: "c2" },
        { type: "tool-call", toolName: "search_symbol", status: { type: "complete" }, toolCallId: "c3" },
        { type: "tool-call", toolName: "write_to_file", status: { type: "complete" }, toolCallId: "c4" },
        { type: "tool-call", toolName: "calculate_beam", status: { type: "complete" }, toolCallId: "c5" },
        { type: "text", text: "最终结果" },
      ],
      status: { type: "complete" },
    };

    render(<SessionTimeline />);

    const mainTrigger = screen.getAllByText(/用时 12s/u)[0];
    fireEvent.click(mainTrigger);

    expect(screen.getAllByText("读取").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Pwsh").length).toBeGreaterThan(0);
    expect(screen.getAllByText("搜索").length).toBeGreaterThan(0);
    expect(screen.getAllByText("编辑").length).toBeGreaterThan(0);
    expect(screen.getAllByText("运行").length).toBeGreaterThan(0);
  });

  it("renders intermediate text parts inline within the expanded timeline", () => {
    mockTiming = { totalStreamTime: 8_000 };
    mockState.message = {
      parts: [
        { type: "text", text: "我先检查一下配置..." },
        { type: "tool-call", toolName: "read_file", status: { type: "complete" }, toolCallId: "c1" },
        { type: "text", text: "正在根据文件内容进行分析..." },
        { type: "tool-call", toolName: "calculate_beam", status: { type: "complete" }, toolCallId: "c2" },
        { type: "text", text: "这是最后的权威报告。" },
      ],
      status: { type: "complete" },
    };

    render(<SessionTimeline />);

    const mainTrigger = screen.getAllByText(/用时 8s/u)[0];
    fireEvent.click(mainTrigger);

    // Intermediate text parts are rendered in the timeline
    expect(screen.getByText("我先检查一下配置...")).toBeInTheDocument();
    expect(screen.getByText("正在根据文件内容进行分析...")).toBeInTheDocument();
  });

  it("shows live timing label while streaming", () => {
    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "calculate_beam",
          status: { type: "running" },
          toolCallId: "call-run",
        },
      ],
      status: { type: "running" },
    };

    render(<SessionTimeline />);

    expect(screen.getAllByText(/用时 \d+s/).length).toBeGreaterThan(0);
  });

  it("immediately renders SessionTimeline with waiting thinking step when message starts streaming with empty parts", () => {
    mockState.message = {
      parts: [],
      status: { type: "running" },
    };

    const { container } = render(<SessionTimeline />);

    expect(screen.getByText("正在思考中...")).toBeInTheDocument();
    expect(screen.getByText("正在思考中...")).toHaveClass("shimmer");
    expect(container.querySelector('[data-slot="loading-state"]')).toBeInTheDocument();
  });

  it("appends waiting step at the bottom of timeline after completed tool while still streaming", () => {
    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "read_file",
          status: { type: "complete" },
          toolCallId: "call-done",
        },
      ],
      status: { type: "running" },
    };

    const { container } = render(<SessionTimeline />);

    expect(screen.getByText("read_file")).toBeInTheDocument();
    expect(screen.getByText("正在思考中...")).toBeInTheDocument();
    expect(screen.getByText("正在思考中...")).toHaveClass("shimmer");
    expect(container.querySelector('[data-slot="loading-state"]')).toBeInTheDocument();
  });

  it("auto-collapses when streaming transitions to complete", () => {
    mockTiming = { totalStreamTime: 3_000 };
    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "read_file",
          status: { type: "complete" },
          toolCallId: "call-done",
        },
      ],
      status: { type: "running" },
    };

    const { rerender } = render(<SessionTimeline />);
    expect(screen.getByText("正在思考中...")).toBeInTheDocument();

    mockState.message = {
      ...mockState.message,
      status: { type: "complete" },
    };
    rerender(<SessionTimeline />);

    // Now complete: the waiting step is removed, timeline collapses to duration
    expect(screen.queryByText("正在思考中...")).not.toBeInTheDocument();
    expect(screen.getAllByText("用时 3s")[0]).toBeInTheDocument();
  });

  it("ensures duration label, reasoning title, and tool calls have no shimmer effect", () => {
    mockState.message = {
      parts: [
        {
          type: "reasoning",
          text: "深入思考问题中...",
          status: { type: "running" },
          id: "r-stream",
        },
        {
          type: "tool-call",
          toolName: "read_file",
          status: { type: "running" },
          toolCallId: "call-stream",
        },
      ],
      status: { type: "running" },
    };

    render(<SessionTimeline />);

    // Duration label should NOT have shimmer class
    const durationElements = screen.getAllByText(/用时 \d+s/);
    durationElements.forEach((el) => {
      expect(el).not.toHaveClass("shimmer");
    });

    // Reasoning title "深度思考" should NOT have shimmer class
    const reasoningTitle = screen.getByText("深度思考");
    expect(reasoningTitle).not.toHaveClass("shimmer");

    // Tool action label should NOT have shimmer class
    const toolLabel = screen.getAllByText("读取")[0];
    expect(toolLabel).not.toHaveClass("shimmer");
  });

  it("auto-expands reasoning step while running and collapses on complete", () => {
    mockState.message = {
      parts: [
        {
          type: "reasoning",
          text: "正在推演核心逻辑...",
          status: { type: "running" },
          id: "r1",
        },
      ],
      status: { type: "running" },
    };

    const { rerender } = render(<SessionTimeline />);

    // When running, the reasoning step is auto-expanded, so text is directly visible
    expect(screen.getByText("深度思考")).toBeInTheDocument();
    expect(screen.getByText("正在推演核心逻辑...")).toBeInTheDocument();

    // Transition to complete
    mockState.message = {
      parts: [
        {
          type: "reasoning",
          text: "正在推演核心逻辑...",
          status: { type: "complete" },
          id: "r1",
        },
      ],
      status: { type: "running" },
    };
    rerender(<SessionTimeline />);

    // Now reasoning step is auto-collapsed, its collapsible content is not visible/rendered
    const reasoningText = screen.queryByText("正在推演核心逻辑...");
    if (reasoningText) {
      expect(reasoningText).not.toBeVisible();
    } else {
      expect(reasoningText).toBeNull();
    }
  });

  it("auto-expands tool step while running and collapses on complete", () => {
    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "run_command",
          args: { command: "pwsh -c dir" },
          status: { type: "running" },
          toolCallId: "t1",
        },
      ],
      status: { type: "running" },
    };

    const { rerender } = render(<SessionTimeline />);

    // When running, tool call is auto-expanded
    expect(screen.getByText("Request")).toBeInTheDocument();
    expect(screen.getByText(/pwsh -c dir/)).toBeInTheDocument();
    expect(screen.getByText("工具正在运行中…")).toBeInTheDocument();

    // Transition to complete
    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "run_command",
          args: { command: "pwsh -c dir" },
          result: { stdout: "success" },
          status: { type: "complete" },
          toolCallId: "t1",
        },
      ],
      status: { type: "running" },
    };
    rerender(<SessionTimeline />);

    // Tool step auto-collapses, Request is hidden/unmounted
    const requestText = screen.queryByText("Request");
    if (requestText) {
      expect(requestText).not.toBeVisible();
    } else {
      expect(requestText).toBeNull();
    }
  });

  it("allows user to manually collapse during running and manually expand after complete", () => {
    mockState.message = {
      parts: [
        {
          type: "reasoning",
          text: "推演过程文本",
          status: { type: "running" },
          id: "r1",
        },
      ],
      status: { type: "running" },
    };

    const { rerender } = render(<SessionTimeline />);

    // Initially running -> auto expanded
    expect(screen.getByText("推演过程文本")).toBeVisible();

    // User manually clicks trigger to collapse while running
    const reasoningTrigger = screen.getByRole("button", { name: /深度思考/u });
    fireEvent.click(reasoningTrigger);
    expect(screen.queryByText("推演过程文本")).toBeNull();

    // Model completes thinking
    mockState.message = {
      parts: [
        {
          type: "reasoning",
          text: "推演过程文本",
          status: { type: "complete" },
          id: "r1",
        },
      ],
      status: { type: "running" },
    };
    rerender(<SessionTimeline />);

    // Remains collapsed after complete
    expect(screen.queryByText("推演过程文本")).toBeNull();

    // User manually clicks trigger to expand and view history
    fireEvent.click(reasoningTrigger);
    expect(screen.getByText("推演过程文本")).toBeInTheDocument();
  });

  it("renders fixed divider line under CollapsibleTrigger", () => {
    mockTiming = { totalStreamTime: 2_000 };
    mockState.message = {
      parts: [
        {
          type: "reasoning",
          text: "思考完成",
          status: { type: "complete" },
        },
      ],
      status: { type: "complete" },
    };

    const { container } = render(<SessionTimeline />);
    const divider = container.querySelector('[data-slot="tool-timeline-divider"]');
    expect(divider).toBeInTheDocument();
    expect(divider).toHaveClass("border-b", "border-border/40");
  });

  it("auto-collapses timeline when final text starts streaming and process is complete", () => {
    mockTiming = { totalStreamTime: 3_000 };
    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "read_file",
          status: { type: "complete" },
          toolCallId: "c1",
        },
      ],
      status: { type: "running" },
    };

    const { rerender } = render(<SessionTimeline />);
    expect(screen.getByText("正在思考中...")).toBeInTheDocument();

    mockState.message = {
      parts: [
        {
          type: "tool-call",
          toolName: "read_file",
          status: { type: "complete" },
          toolCallId: "c1",
        },
        {
          type: "text",
          text: "根据工程规范，该梁截面满足承载力要求。",
        },
      ],
      status: { type: "running" },
    };
    rerender(<SessionTimeline />);

    expect(screen.queryByText("正在思考中...")).not.toBeInTheDocument();
    expect(screen.getAllByText(/用时 \d+s/).length).toBeGreaterThan(0);
  });
});
