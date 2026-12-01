import { render, screen } from "@testing-library/react";
import type { PropsWithChildren, ReactElement } from "react";

import { Thread } from "@/components/assistant-ui/elements/thread.aui";

type TestMessage = {
  role: "user" | "assistant";
  parts: readonly { type: string; text?: string }[];
};

const mockAssistantState = {
  thread: {
    capabilities: { attachments: false, dictation: false },
    isDisabled: false,
    isEmpty: false,
    isLoading: false,
    isRunning: true,
    messages: [
      { role: "user", parts: [{ type: "text", text: "开始" }] },
      { role: "assistant", parts: [] },
    ] as TestMessage[],
  },
  threads: { isLoading: false, mainThreadId: "thread-a" },
  composer: { text: "", attachments: [], dictation: null },
};

let mockTodos: unknown;

jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: () => mockTodos,
  useLangChainError: () => undefined,
  useLangChainInterruptState: () => undefined,
}));

jest.mock("@assistant-ui/react", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  const Container = ({ children, ...props }: PropsWithChildren) =>
    React.createElement("div", props, children);
  const Button = ({ children, ...props }: PropsWithChildren) =>
    React.createElement("button", props, children);

  return {
    useAui: () => ({}),
    AuiIf: ({
      condition,
      children,
    }: PropsWithChildren<{
      condition: boolean | ((state: typeof mockAssistantState) => boolean);
    }>) => {
      const visible =
        typeof condition === "function"
          ? condition(mockAssistantState)
          : condition;
      return visible ? children : null;
    },
    ComposerPrimitive: {
      Unstable_TriggerPopoverRoot: Container,
      Root: Container,
      AttachmentDropzone: Container,
      Input: ({ maxRows, ...props }: { maxRows?: number }) => {
        void maxRows;
        return React.createElement("textarea", props);
      },
      Send: Button,
      Cancel: Button,
    },
    ThreadPrimitive: {
      Root: Container,
      Viewport: ({
        turnAnchor,
        children,
        ...props
      }: PropsWithChildren<{ turnAnchor?: string }>) => {
        void turnAnchor;
        return React.createElement("div", props, children);
      },
      ViewportFooter: ({ children, ...props }: PropsWithChildren) =>
        React.createElement(
          "div",
          { ...props, "data-slot": "aui_thread-viewport-footer" },
          children,
        ),
      Messages: () => null,
      ScrollToBottom: ({
        render,
        children,
      }: PropsWithChildren<{ render: ReactElement }>) =>
        React.cloneElement(render, undefined, children),
    },
    ActionBarMorePrimitive: {},
    ActionBarPrimitive: {},
    BranchPickerPrimitive: {},
    ErrorPrimitive: {},
    MessagePrimitive: {},
    unstable_useMentionAdapter: () => ({}),
    unstable_useTriggerPopoverRootContext: () => ({
      subscribeAria: () => () => {},
      getActiveAria: () => null,
    }),
    groupPartByType: jest.fn(),
    useAuiState: (selector: (state: typeof mockAssistantState) => unknown) =>
      selector(mockAssistantState),
  };
});

jest.mock("@/components/assistant-ui/elements/attachment.aui", () => ({
  ComposerAttachments: () => null,
  UserMessageAttachments: () => null,
}));
jest.mock("@/components/assistant-ui/elements/conversation-map.aui", () => ({
  ConversationMapAui: () => null,
}));
jest.mock("@/components/assistant-ui/elements/model-selector.aui", () => ({
  ModelSelector: () => null,
}));
jest.mock("@/components/assistant-ui/elements/empty-state", () => ({
  EmptyState: ({ children }: PropsWithChildren) => <div>{children}</div>,
  EmptyStateGreeting: ({ children }: PropsWithChildren) => (
    <div>{children}</div>
  ),
}));
jest.mock("@/components/assistant-ui/elements/file", () => ({
  File: () => null,
}));
jest.mock(
  "@/components/assistant-ui/elements/follow-up-suggestions.aui",
  () => ({
    ThreadFollowupSuggestions: () => null,
  }),
);
jest.mock("@/components/assistant-ui/elements/image", () => ({
  Image: () => null,
}));
jest.mock("@/components/assistant-ui/elements/markdown-text", () => ({
  MarkdownText: () => null,
}));
jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: () => null,
  ReasoningContent: ({ children }: PropsWithChildren) => <div>{children}</div>,
  ReasoningRoot: ({ children }: PropsWithChildren) => <div>{children}</div>,
  ReasoningText: ({ children }: PropsWithChildren) => <div>{children}</div>,
  ReasoningTrigger: () => null,
}));
jest.mock("@/components/assistant-ui/elements/tool-fallback.aui", () => ({
  ToolFallback: () => null,
}));
jest.mock("@/components/assistant-ui/elements/tool-group.aui", () => ({
  ToolGroupContent: ({ children }: PropsWithChildren) => <div>{children}</div>,
  ToolGroupRoot: ({ children }: PropsWithChildren) => <div>{children}</div>,
  ToolGroupTrigger: () => null,
}));
jest.mock("@/components/assistant-ui/elements/tooltip-icon-button", () => ({
  TooltipIconButton: ({
    tooltip,
    ...props
  }: PropsWithChildren<{ tooltip: string }>) => (
    <button aria-label={tooltip} {...props} />
  ),
}));
jest.mock("@/components/assistant-ui/elements/surfaces", () => ({
  ghostButton: "",
  inkButton: "",
  paper: "",
}));
jest.mock("@/components/ui/button", () => ({
  Button: ({ children, ...props }: PropsWithChildren) => (
    <button {...props}>{children}</button>
  ),
}));
jest.mock("@/components/ui/skeleton", () => ({
  Skeleton: (props: object) => <div {...props} />,
}));
jest.mock("@lobehub/icons", () => ({ ModelIcon: () => null }));

describe("Thread typing indicator", () => {
  beforeEach(() => {
    mockTodos = undefined;
    mockAssistantState.thread.messages[1] = { role: "assistant", parts: [] };
  });

  it("keeps the current plan accessible while waiting for assistant content", () => {
    mockTodos = [
      { content: "读取模型", status: "completed" },
      { content: "检查荷载组合", status: "in_progress" },
    ];
    render(<Thread autoFocus={false} />);

    expect(
      screen.getByRole("button", { name: "收起任务列表，1/2 项已完成" }),
    ).toBeVisible();
    expect(screen.getByRole("list", { name: "任务列表" })).toHaveTextContent(
      "检查荷载组合",
    );
    expect(
      document.querySelector('[data-slot="typing-indicator"]'),
    ).toBeInTheDocument();
  });

  it("uses the viewport footer control slot only while waiting for the first assistant content", () => {
    const view = render(<Thread autoFocus={false} />);

    const indicator = document.querySelector('[data-slot="typing-indicator"]')!;
    expect(
      indicator.closest('[data-slot="aui_thread-viewport-footer"]'),
    ).toBeInTheDocument();
    expect(
      document.querySelector(".aui-thread-scroll-to-bottom"),
    ).not.toBeInTheDocument();

    mockAssistantState.thread.isRunning = false;
    mockAssistantState.thread.messages[1] = {
      role: "assistant",
      parts: [{ type: "text", text: "第一段回复" }],
    };
    view.rerender(<Thread autoFocus={false} />);

    expect(
      document.querySelector('[data-slot="typing-indicator"]'),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "回到底部" }),
    ).toBeInTheDocument();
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
