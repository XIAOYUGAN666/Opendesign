import React, { type PropsWithChildren, type ReactNode } from "react";
import { render, screen } from "@testing-library/react";

type MessagePart = { type: string; text?: string };

const mockState = {
  thread: {
    capabilities: { attachments: false, dictation: false },
    isDisabled: false,
    isEmpty: false,
    isLoading: false,
    isRunning: true,
    messages: [
      { role: "user", parts: [{ type: "text", text: "开始" }] },
      { role: "assistant", parts: [] as MessagePart[] },
    ],
  },
  threads: { isLoading: false },
  message: {
    role: "assistant",
    composer: { isEditing: false },
    isCopied: false,
    status: { type: "running" },
    parts: [] as MessagePart[],
  },
  composer: { dictation: null },
};

function mockContainer({
  children,
  turnAnchor,
  ...props
}: PropsWithChildren<{ turnAnchor?: string }>) {
  void turnAnchor;
  return React.createElement("div", props, children);
}

function mockButton({ children, ...props }: PropsWithChildren) {
  return React.createElement("button", props, children);
}

function mockNull() {
  return null;
}

function mockShimmerLabel({
  children,
  ...props
}: React.ComponentProps<"span">) {
  return <span {...props}>{children}</span>;
}

function MockAuiIf({
  condition,
  children,
}: PropsWithChildren<{
  condition: boolean | ((state: typeof mockState) => boolean);
}>) {
  const visible =
    typeof condition === "function" ? condition(mockState) : condition;
  return visible ? <>{children}</> : null;
}

function MockMessages({
  children,
}: {
  children?: (() => ReactNode) | ReactNode;
}) {
  return typeof children === "function" ? <>{children()}</> : null;
}

function MockGroupedParts({
  children,
}: {
  children: (info: { part: MessagePart; children: ReactNode }) => ReactNode;
}) {
  const isWaiting =
    mockState.message.status.type === "running" &&
    mockState.message.parts.length === 0;
  const part = isWaiting
    ? { type: "indicator" }
    : { type: "text", text: "第一段回复" };

  return <>{children({ part, children: null })}</>;
}

jest.mock("@/components/assistant-ui/elements/attachment.aui", () => ({
  ComposerAttachments: mockNull,
  UserMessageAttachments: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/conversation-map.aui", () => ({
  ConversationMapAui: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/chain-of-thought.aui", () => ({
  ChainOfThought: ({ empty }: { empty?: boolean }) => (
    <div data-slot="chain-of-thought" data-testid="chain-of-thought">
      {empty && <div data-slot="generation-grid-icon" />}
    </div>
  ),
  ReasoningStepItem: () => null,
  ToolStepItem: () => null,
}));
jest.mock("@/components/assistant-ui/elements/empty-state", () => ({
  EmptyState: mockContainer,
  EmptyStateGreeting: mockContainer,
}));
jest.mock("@/components/assistant-ui/elements/file", () => ({ File: mockNull }));
jest.mock("@/components/assistant-ui/elements/follow-up-suggestions.aui", () => ({
  ThreadFollowupSuggestions: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/image", () => ({ Image: mockNull }));
jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: mockNull,
  ReasoningContent: mockContainer,
  ReasoningRoot: mockContainer,
  ReasoningText: mockContainer,
  ReasoningTrigger: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/markdown-text", () => ({
  MarkdownText: ({ text }: { text?: string }) => (
    <span data-testid="markdown-text">{text}</span>
  ),
}));
jest.mock("@/components/assistant-ui/elements/tool-fallback.aui", () => ({
  ToolFallback: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/todo-list", () => ({
  TodoListPopover: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/tooltip-icon-button", () => ({
  TooltipIconButton: mockButton,
}));
jest.mock("@/components/assistant-ui/elements/typing-indicator", () => ({
  TypingIndicator: () => <div data-testid="typing-indicator" />,
}));
jest.mock("@/components/assistant-ui/elements/surfaces", () => ({
  ghostButton: "",
  inkButton: "",
  paper: "",
  ShimmerLabel: mockShimmerLabel,
}));
jest.mock("@/components/ui/button", () => ({ Button: mockButton }));
jest.mock("@/components/ui/skeleton", () => ({ Skeleton: mockNull }));
jest.mock("@lobehub/icons", () => ({ ModelIcon: mockNull }));
jest.mock("lucide-react", () => ({
  ArrowDownIcon: mockNull,
  ArrowUpIcon: mockNull,
  CheckIcon: mockNull,
  ChevronLeftIcon: mockNull,
  ChevronRightIcon: mockNull,
  CopyIcon: mockNull,
  DownloadIcon: mockNull,
  MicIcon: mockNull,
  MoreHorizontalIcon: mockNull,
  PencilIcon: mockNull,
  PlusIcon: mockNull,
  RefreshCwIcon: mockNull,
  SquareIcon: mockNull,
}));

jest.mock("@assistant-ui/react", () => ({
  ActionBarMorePrimitive: {
    Content: mockNull,
    Root: mockNull,
    Trigger: mockNull,
  },
  ActionBarPrimitive: {
    Copy: mockNull,
    ExportMarkdown: mockNull,
    Reload: mockNull,
    Root: mockNull,
  },
  AuiIf: MockAuiIf,
  BranchPickerPrimitive: {
    Count: mockNull,
    Next: mockNull,
    Number: mockNull,
    Previous: mockNull,
    Root: mockNull,
  },
  ComposerPrimitive: {
    AddAttachment: mockButton,
    AttachmentDropzone: mockContainer,
    Cancel: mockButton,
    Dictate: mockButton,
    Input: ({ maxRows, ...props }: { maxRows?: number }) => {
      void maxRows;
      return React.createElement("textarea", props);
    },
    Root: mockContainer,
    Send: mockButton,
    StopDictation: mockButton,
  },
  ErrorPrimitive: { Message: mockNull, Root: mockNull },
  MessagePrimitive: {
    Error: mockNull,
    GroupedParts: MockGroupedParts,
    Parts: mockNull,
    Root: mockContainer,
  },
  ThreadPrimitive: {
    Messages: MockMessages,
    Root: mockContainer,
    ScrollToBottom: ({
      render,
      children,
    }: PropsWithChildren<{ render?: React.ReactElement }>) =>
      render ? React.cloneElement(render, undefined, children) : <div>{children}</div>,
    Viewport: mockContainer,
    ViewportFooter: mockContainer,
  },
  groupPartByType: () => [],
  useAuiState: (selector: (state: typeof mockState) => unknown) =>
    selector(mockState),
}));

import { Thread } from "@/components/assistant-ui/elements/thread.aui";

describe("Thread assistant indicator", () => {
  beforeEach(() => {
    jest.useFakeTimers();
    mockState.message.parts = [];
    mockState.message.status = { type: "running" };
    mockState.thread.isRunning = true;
    mockState.thread.messages[1].parts = [];
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it("renders the thinking waiting state inside the assistant message before content arrives", () => {
    const view = render(<Thread autoFocus={false} />);

    const cot = document.querySelector('[data-slot="chain-of-thought"]')!;
    expect(cot).toBeInTheDocument();
    expect(
      cot.closest('[data-slot="aui_assistant-message-content"]'),
    ).toBeInTheDocument();
    expect(document.querySelector('[data-slot="generation-grid-icon"]')).toBeInTheDocument();
    expect(document.querySelector('[data-slot="generation-loader"]')).not.toBeInTheDocument();
    expect(screen.getByTestId("typing-indicator")).toBeInTheDocument();

    mockState.thread.isRunning = false;
    mockState.message.parts = [{ type: "text", text: "第一段回复" }];
    mockState.thread.messages[1].parts = mockState.message.parts;
    view.rerender(<Thread autoFocus={false} />);

    expect(document.querySelector('[data-slot="generation-grid-icon"]')).not.toBeInTheDocument();
    expect(screen.queryByTestId("typing-indicator")).not.toBeInTheDocument();
    expect(screen.getByTestId("markdown-text")).toHaveTextContent("第一段回复");
    expect(jest.getTimerCount()).toBe(0);
  });
});
