import React from "react";
import { render, screen, fireEvent, act } from "@testing-library/react";
import {
  ChainOfThought,
  getToolVisualMeta,
  EXACT_TOOL_MAP,
} from "@/components/assistant-ui/elements/chain-of-thought.aui";
import { WrenchIcon, FileTextIcon, SearchIcon, TerminalIcon, BoxIcon } from "lucide-react";

let mockAuiParts: any[] = [];
let mockMessageStatus: any = { type: "running" };

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: any) => any) =>
    selector({
      message: {
        parts: mockAuiParts,
        status: mockMessageStatus,
      },
    }),
}));

jest.mock("@/components/assistant-ui/elements/markdown-text", () => ({
  MarkdownText: ({ text }: { text?: string }) => (
    <div data-testid="markdown-text">{text ?? "Mock Markdown"}</div>
  ),
}));

describe("getToolVisualMeta", () => {
  it("resolves exact matches from EXACT_TOOL_MAP", () => {
    const readRunning = getToolVisualMeta("read_file", true);
    expect(readRunning.icon).toBe(FileTextIcon);
    expect(readRunning.verb).toBe("读取");
    expect(readRunning.displayText).toBe("正在读取 read_file");

    const readDone = getToolVisualMeta("read_file", false);
    expect(readDone.displayText).toBe("已读取 read_file");

    const execRunning = getToolVisualMeta("run_command", true);
    expect(execRunning.icon).toBe(TerminalIcon);
    expect(execRunning.displayText).toBe("正在执行 run_command");

    const searchDone = getToolVisualMeta("web_search", false);
    expect(searchDone.icon).toBe(SearchIcon);
    expect(searchDone.displayText).toBe("已检索 web_search");
  });

  it("resolves prefix rules for unknown tools with recognized prefixes", () => {
    const queryRunning = getToolVisualMeta("query_model_info", true);
    expect(queryRunning.icon).toBe(SearchIcon);
    expect(queryRunning.verb).toBe("查询");
    expect(queryRunning.displayText).toBe("正在查询 query_model_info");

    const rfemDone = getToolVisualMeta("rfem_create_surface", false);
    expect(rfemDone.icon).toBe(BoxIcon);
    expect(rfemDone.verb).toBe("建模");
    expect(rfemDone.displayText).toBe("已建模 rfem_create_surface");
  });

  it("falls back to WrenchIcon and 调用 for unrecognized tools", () => {
    const fallbackRunning = getToolVisualMeta("my_custom_tool", true);
    expect(fallbackRunning.icon).toBe(WrenchIcon);
    expect(fallbackRunning.verb).toBe("调用");
    expect(fallbackRunning.displayText).toBe("正在调用 my_custom_tool");

    const fallbackDone = getToolVisualMeta("my_custom_tool", false);
    expect(fallbackDone.displayText).toBe("已调用 my_custom_tool");
  });
});

describe("ChainOfThought Component", () => {
  beforeEach(() => {
    jest.useFakeTimers();
    mockAuiParts = [];
    mockMessageStatus = { type: "running" };
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it("renders empty state correctly with timer and waiting state without ellipsis", () => {
    const { container } = render(<ChainOfThought empty={true} />);

    // Top bar shows timer
    expect(screen.getByText(/用时 0s/)).toBeInTheDocument();

    // In running state, chevron button is NOT rendered
    expect(screen.queryByRole("button", { name: /思维链/ })).not.toBeInTheDocument();

    // Bottom waiting state has '正在思考中' with NO ellipsis
    const waitingNode = screen.getByText("正在思考中");
    expect(waitingNode).toBeInTheDocument();
    expect(screen.queryByText(/正在思考中\.\.\./)).not.toBeInTheDocument();

    // Contains 3x3 grid dot loading icon without any text below
    expect(container.querySelector('[data-slot="generation-grid-icon"]')).toBeInTheDocument();
    expect(screen.queryByText("生成中")).not.toBeInTheDocument();
  });

  it("renders running group with reasoning, tool, and bottom waiting step, fixed open", () => {
    mockAuiParts = [
      {
        type: "reasoning",
        text: "正在分析受力参数...",
        status: { type: "running" },
      },
      {
        type: "tool-call",
        toolName: "read_file",
        args: { path: "main.py" },
        status: { type: "running" },
      },
    ];

    render(
      <ChainOfThought
        group={{
          type: "group-chainOfThought",
          status: { type: "running" },
          indices: [0, 1],
        }}
      />,
    );

    // Fixed open: chevron button is not present
    expect(screen.queryByRole("button", { name: /思维链/ })).not.toBeInTheDocument();

    // Reasoning step item
    expect(screen.getByText(/深度思考/)).toBeInTheDocument();

    // Tool step item
    expect(screen.getByText("正在读取 read_file")).toBeInTheDocument();

    // Bottom waiting item is rendered
    expect(screen.getByText("正在思考中")).toBeInTheDocument();
  });

  it("renders completed group collapsed by default with chevron toggle button, and no waiting item", () => {
    mockMessageStatus = { type: "complete" };
    mockAuiParts = [
      {
        type: "reasoning",
        text: "分析完成",
        status: { type: "complete" },
      },
      {
        type: "tool-call",
        toolName: "execute",
        args: { cmd: "cargo check" },
        result: { exitCode: 0 },
        status: { type: "complete" },
      },
    ];

    render(
      <ChainOfThought
        group={{
          type: "group-chainOfThought",
          status: { type: "complete" },
          indices: [0, 1],
        }}
      />,
    );

    // When completed, the entire top row is rendered as the trigger button
    const toggleRowButton = screen.getByRole("button", { name: /展开思维链/ });
    expect(toggleRowButton).toBeInTheDocument();
    expect(toggleRowButton).toHaveClass("w-full");
    // Elapsed time text is located inside this row button
    expect(toggleRowButton).toHaveTextContent(/用时 \d+s/);

    // Bottom waiting item is NOT rendered
    expect(screen.queryByText("正在思考中")).not.toBeInTheDocument();

    // Clicking the row button expands the group
    fireEvent.click(toggleRowButton);
    expect(screen.getByRole("button", { name: /收起思维链/ })).toBeInTheDocument();

    // Tool item reflects complete status after expanding
    expect(screen.getByText("已执行 execute")).toBeInTheDocument();
  });

  it("expands reasoning details and tool details on click", () => {
    mockMessageStatus = { type: "complete" };
    mockAuiParts = [
      {
        type: "reasoning",
        text: "这里是详细推导内容",
        status: { type: "complete" },
      },
      {
        type: "tool-call",
        toolName: "read_file",
        args: { path: "config.json" },
        result: { valid: true },
        status: { type: "complete" },
      },
    ];

    render(
      <ChainOfThought
        group={{
          type: "group-chainOfThought",
          status: { type: "complete" },
          indices: [0, 1],
        }}
      />,
    );

    // Open chain-of-thought
    const toggleBtn = screen.getByRole("button", { name: /展开思维链/ });
    fireEvent.click(toggleBtn);

    // Expand reasoning
    const reasoningBtn = screen.getByText(/深度思考/);
    fireEvent.click(reasoningBtn);
    expect(screen.getByText("这里是详细推导内容")).toBeInTheDocument();

    // Expand tool
    const toolBtn = screen.getByText("已读取 read_file");
    fireEvent.click(toolBtn);
    expect(screen.getByText(/config\.json/)).toBeInTheDocument();
  });

  it("renders children directly when provided under Scheme A standard GroupedParts recursion", () => {
    mockMessageStatus = { type: "running" };

    render(
      <ChainOfThought
        group={{
          type: "group-chainOfThought",
          status: { type: "running" },
          indices: [0, 1],
        }}
      >
        <div data-testid="child-reasoning">子推理步骤</div>
        <div data-testid="child-tool">子工具步骤</div>
      </ChainOfThought>,
    );

    expect(screen.getByTestId("child-reasoning")).toBeInTheDocument();
    expect(screen.getByTestId("child-tool")).toBeInTheDocument();
    // Bottom waiting item is also rendered below children
    expect(screen.getByText("正在思考中")).toBeInTheDocument();
  });
});
