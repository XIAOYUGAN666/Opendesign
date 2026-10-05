import { render, screen } from "@testing-library/react";

let mockState = {
  message: {
    id: "msg-1",
    parts: [] as any[],
    status: { type: "complete" as const },
    isLast: true,
  },
  thread: {
    isRunning: false,
  },
};

jest.mock("@lobehub/icons", () => ({ ModelIcon: () => null }));

jest.mock("@/components/assistant-ui/elements/markdown-text", () => ({
  MarkdownText: () => null,
}));

jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: () => null,
  ReasoningContent: () => null,
  ReasoningRoot: () => null,
  ReasoningText: () => null,
  ReasoningTrigger: () => null,
}));

jest.mock("@assistant-ui/react", () => {
  const React = require("react");
  return {
    useAuiState: (selector: (s: typeof mockState) => any) =>
      selector(mockState),
    useMessageTiming: () => ({ totalStreamTime: 3_000 }),
    makeAssistantDataUI: (config: any) => config,
    MessagePrimitive: {
      Root: ({ children, ...props }: any) => (
        <div data-testid="message-root" {...props}>
          {children}
        </div>
      ),
      Parts: ({ children }: any) => {
        return (
          <div data-testid="message-parts">
            {mockState.message.parts.map((part, index) => (
              <React.Fragment key={index}>
                {typeof children === "function" ? children({ part }) : null}
              </React.Fragment>
            ))}
          </div>
        );
      },
      Error: ({ children }: any) => children,
    },
    ErrorPrimitive: {
      Root: ({ children }: any) => <div>{children}</div>,
      Message: () => <span>Error message</span>,
    },
    BranchPickerPrimitive: {
      Root: () => null,
    },
    ActionBarPrimitive: {
      Root: () => null,
      Copy: () => null,
      Reload: () => null,
      ExportMarkdown: () => null,
    },
    ActionBarMorePrimitive: {
      Root: () => null,
      Trigger: () => null,
      Content: () => null,
      Item: () => null,
    },
    AuiIf: () => null,
  };
});

jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterrupts: () => [],
}));

jest.mock("@/components/chat/knowledge-citation-text-part", () => ({
  KnowledgeCitationTextPart: ({ text }: any) => (
    <div data-testid="citation-text">{text}</div>
  ),
}));

import { AssistantMessage } from "@/components/assistant-ui/assistant-message";

describe("AssistantMessage", () => {
  beforeEach(() => {
    mockState = {
      message: {
        id: "msg-1",
        parts: [],
        status: { type: "complete" },
        isLast: true,
      },
      thread: {
        isRunning: false,
      },
    };
  });

  it("renders text directly without timeline when no tool/reasoning exists", () => {
    mockState.message.parts = [
      { type: "text", text: "这是最终给用户的完整回答" },
    ];

    render(<AssistantMessage />);

    // Final answer text is rendered
    expect(screen.getByTestId("citation-text")).toHaveTextContent(
      "这是最终给用户的完整回答",
    );
    // No tool timeline rendered
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("renders timeline at top and text outside/below when tools are used", () => {
    mockState.message.parts = [
      {
        type: "reasoning",
        text: "深度思考中...",
        status: { type: "complete" },
      },
      {
        type: "tool-call",
        toolName: "rfem_calculate",
        status: { type: "complete" },
        toolCallId: "c1",
      },
      { type: "text", text: "计算完成，结构跨度12米，验算合格。" },
    ];

    render(<AssistantMessage />);

    // Tool timeline summary button exists with duration
    expect(screen.getByRole("button")).toBeInTheDocument();
    expect(screen.getAllByText("用时 3s").length).toBeGreaterThan(0);

    // The text part is rendered in message parts OUTSIDE of timeline
    const textElement = screen.getByTestId("citation-text");
    expect(textElement).toHaveTextContent("计算完成，结构跨度12米，验算合格。");
  });

  it("isolates intermediate text into timeline and only renders the last text part outside", () => {
    mockState.message.parts = [
      { type: "text", text: "中间过程说明：开始解析模型..." },
      {
        type: "tool-call",
        toolName: "read_file",
        status: { type: "complete" },
        toolCallId: "c1",
      },
      { type: "text", text: "最终结论：模型验证全部通过。" },
    ];

    render(<AssistantMessage />);

    // Outside citation-text only renders the final text part
    const citationTexts = screen.getAllByTestId("citation-text");
    expect(citationTexts).toHaveLength(1);
    expect(citationTexts[0]).toHaveTextContent("最终结论：模型验证全部通过。");
  });
});

// These tests cover message presentation; real Lexical interaction is covered in Playwright.
jest.mock("@assistant-ui/react-lexical", () => ({
  LexicalComposerInput: () => null,
}));
jest.mock(
  "@/components/assistant-ui/elements/composer-trigger-popover.aui",
  () => ({ ComposerTriggerPopover: () => null }),
);
jest.mock("@/components/assistant-ui/elements/directive-text.aui", () => ({
  createDirectiveText: () => () => null,
}));
