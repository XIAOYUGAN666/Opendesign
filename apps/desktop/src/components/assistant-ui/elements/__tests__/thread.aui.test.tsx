import React from "react";
import { render, screen } from "@testing-library/react";

let mockState = {
  thread: {
    isEmpty: true,
    isLoading: false,
    isDisabled: false,
    isRunning: false,
    messages: [],
    capabilities: { attachments: false },
  },
  threads: { isLoading: false },
};

function MockAuiIf({
  condition,
  children,
}: {
  condition: boolean | ((state: typeof mockState) => boolean);
  children: React.ReactNode;
}) {
  const visible =
    typeof condition === "function" ? condition(mockState) : condition;
  return visible ? <>{children}</> : null;
}

function mockPrimitive(tag: "div" | "button" | "textarea") {
  return function Primitive({
    children,
    ...props
  }: React.PropsWithChildren<Record<string, unknown>>) {
    return React.createElement(tag, props, children);
  };
}

jest.mock("@/components/assistant-ui/elements/attachment.aui", () => ({
  ComposerAttachments: () => null,
  UserMessageAttachments: () => null,
}));
jest.mock("@/components/assistant-ui/elements/conversation-map.aui", () => ({
  ConversationMapAui: () => null,
}));
jest.mock("@/components/assistant-ui/elements/empty-state", () => ({
  EmptyState: ({ children }: React.PropsWithChildren) => (
    <div data-testid="empty-state">{children}</div>
  ),
  EmptyStateGreeting: ({ children }: React.PropsWithChildren) => (
    <div>{children}</div>
  ),
}));
jest.mock("@/components/assistant-ui/elements/file", () => ({ File: () => null }));
jest.mock("@/components/assistant-ui/elements/follow-up-suggestions.aui", () => ({
  ThreadFollowupSuggestions: () => null,
}));
jest.mock("@/components/assistant-ui/elements/image", () => ({ Image: () => null }));
jest.mock("@/components/assistant-ui/elements/model-selector.aui", () => ({
  ModelSelector: () => <div data-testid="model-selector" />,
}));
jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: () => null,
  ReasoningContent: () => null,
  ReasoningRoot: () => null,
  ReasoningText: () => null,
  ReasoningTrigger: () => null,
}));
jest.mock("@/components/assistant-ui/elements/streaming-text.aui", () => ({
  StreamingTextPart: () => null,
}));
jest.mock("@/components/assistant-ui/elements/tool-fallback.aui", () => ({
  ToolFallback: () => null,
}));
jest.mock("@/components/assistant-ui/elements/todo-list", () => ({
  TodoListPopover: () => null,
}));
jest.mock("@/components/assistant-ui/elements/tooltip-icon-button", () => ({
  TooltipIconButton: mockPrimitive("button"),
}));
jest.mock("@/components/assistant-ui/elements/typing-indicator", () => ({
  TypingIndicator: () => null,
}));
jest.mock("@lobehub/icons", () => ({ ModelIcon: () => null }));

jest.mock("@assistant-ui/react", () => {
  const Primitive = mockPrimitive("div");
  const Button = mockPrimitive("button");
  const Input = mockPrimitive("textarea");
  return {
    ActionBarMorePrimitive: {},
    ActionBarPrimitive: {},
    AuiIf: MockAuiIf,
    BranchPickerPrimitive: { Root: Primitive },
    ComposerPrimitive: {
      AddAttachment: Button,
      AttachmentDropzone: Primitive,
      Cancel: Button,
      Dictate: Button,
      Input,
      Root: Primitive,
      Send: Button,
      StopDictation: Button,
    },
    ErrorPrimitive: {},
    MessagePrimitive: {
      Content: Primitive,
      Error: Primitive,
      Parts: Primitive,
      Root: Primitive,
    },
    ThreadPrimitive: {
      Cancel: Button,
      Messages: () => null,
      Root: Primitive,
      ScrollToBottom: Button,
      Viewport: Primitive,
      ViewportFooter: Primitive,
    },
    groupPartByType: () => [],
    useAuiState: (selector: (state: typeof mockState) => unknown) =>
      selector(mockState),
  };
});

import { Thread } from "@/components/assistant-ui/elements/thread.aui";

it.each([true, false])("replaces all composer interactions through the generic wrapper (empty=%s)", (isEmpty) => {
  mockState.thread.isEmpty = isEmpty;
  render(<Thread components={{
    ViewportFooterInteraction: () => <button>审批决定</button>,
    ComposerActionBarLeading: () => <button>权限选择</button>,
    ComposerFooter: () => <button>项目选择</button>,
  }} />);
  expect(screen.getByRole("button", { name: "审批决定" })).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.queryByTestId("model-selector")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "权限选择" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "项目选择" })).not.toBeInTheDocument();
});

describe("Thread generic composition", () => {
  beforeEach(() => {
    mockState = {
      thread: {
        isEmpty: true,
        isLoading: false,
        isDisabled: false,
        isRunning: false,
        messages: [],
        capabilities: { attachments: false },
      },
      threads: { isLoading: false },
    };
  });

  test("renders the project footer below the empty-thread composer only", () => {
    const view = render(
      <Thread
        components={{
          Welcome: () => <div data-testid="welcome">欢迎</div>,
          ComposerFooter: () => (
            <div data-testid="composer-footer">项目选择</div>
          ),
        }}
      />,
    );

    const welcome = screen.getByTestId("welcome");
    const input = screen.getByRole("textbox", { name: "消息输入框" });
    const composerFooter = screen.getByTestId("composer-footer");
    expect(welcome.compareDocumentPosition(input)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(input.compareDocumentPosition(composerFooter)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(composerFooter.closest(".aui-composer-root")).not.toBeInTheDocument();

    mockState = {
      ...mockState,
      thread: { ...mockState.thread, isEmpty: false },
    };
    view.rerender(
      <Thread
        components={{
          ComposerFooter: () => (
            <div data-testid="composer-footer">项目选择</div>
          ),
        }}
      />,
    );
    expect(screen.queryByTestId("composer-footer")).not.toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "消息输入框" }),
    ).toBeInTheDocument();
  });

  test("keeps the disabled send reason out of the composer layout", () => {
    render(<Thread sendDisabledReason="发送前请选择一个项目。" />);

    const input = screen.getByRole("textbox", { name: "消息输入框" });
    const send = screen.getByRole("button", { name: "发送消息" });
    expect(input).not.toBeDisabled();
    expect(send).toBeDisabled();
    expect(send).toHaveAttribute(
      "aria-describedby",
      "composer-send-disabled-reason",
    );
    const reason = screen.getByText("发送前请选择一个项目。", {
      exact: true,
    });
    expect(reason).toHaveClass("sr-only");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  test("renders the generic leading composer action before the model selector in empty and active threads", () => {
    const view = render(
      <Thread
        modelSelection={{
          selection: {
            model: "deepseek:deepseek-v4-flash",
            reasoningEffort: "high",
          },
          setSelection: jest.fn(),
        }}
        components={{
          ComposerActionBarLeading: () => (
            <button type="button" data-testid="leading-action">
              权限设置
            </button>
          ),
        }}
      />,
    );

    expect(screen.getByTestId("leading-action")).toBeInTheDocument();
    expect(
      screen
        .getByTestId("leading-action")
        .compareDocumentPosition(screen.getByTestId("model-selector")),
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    mockState = {
      ...mockState,
      thread: { ...mockState.thread, isEmpty: false },
    };
    view.rerender(
      <Thread
        components={{
          ComposerActionBarLeading: () => (
            <button type="button" data-testid="leading-action">
              权限设置
            </button>
          ),
        }}
      />,
    );
    expect(screen.getByTestId("leading-action")).toBeInTheDocument();
  });
});
