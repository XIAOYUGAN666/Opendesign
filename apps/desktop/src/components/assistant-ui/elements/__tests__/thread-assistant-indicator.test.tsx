import React, { type PropsWithChildren, type ReactNode } from "react";
import { fireEvent, render, screen } from "@testing-library/react";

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
  composer: { text: "", attachments: [], dictation: null },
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
  MarkdownText: () => <span data-testid="markdown-text">官方 Markdown</span>,
}));
jest.mock("@/components/assistant-ui/elements/tool-fallback.aui", () => ({
  ToolFallback: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/todo-list", () => ({
  TodoListCard: mockNull,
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
  useAui: () => ({}),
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
    Unstable_TriggerPopoverRoot: mockContainer,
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
  unstable_useMentionAdapter: () => ({}),
  unstable_useTriggerPopoverRootContext: () => ({ subscribeAria: () => () => {}, getActiveAria: () => null }),
  groupPartByType: () => () => [],
  useAuiState: (selector: (state: typeof mockState) => unknown) =>
    selector(mockState),
}));

import { Thread } from "@/components/assistant-ui/elements/thread.aui";
import { ComposerLayoutContext } from "@/components/assistant-ui/elements/composer";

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

  it("does not render a second loading indicator before content arrives", () => {
    const view = render(<Thread autoFocus={false} />);

    expect(document.querySelector('[data-slot="generation-loader"]')).not.toBeInTheDocument();
    expect(screen.getByTestId("typing-indicator")).toBeInTheDocument();

    mockState.thread.isRunning = false;
    mockState.message.parts = [{ type: "text", text: "第一段回复" }];
    mockState.thread.messages[1].parts = mockState.message.parts;
    view.rerender(<Thread autoFocus={false} />);

    expect(screen.queryByTestId("typing-indicator")).not.toBeInTheDocument();
    expect(screen.getByTestId("markdown-text")).toHaveTextContent("官方 Markdown");
    expect(jest.getTimerCount()).toBe(0);
  });
});

it("switches the existing composer to one row and retains its toolbar", () => {
  const stop = jest.fn();
  const view = (compact: boolean) => (
    <ComposerLayoutContext.Provider value={{ compact, waiting: compact ? { stopping: false, onStop: stop } : undefined }}>
      <Thread autoFocus={false} />
    </ComposerLayoutContext.Provider>
  );
  const mounted = render(view(false));
  const shell = document.querySelector('[data-slot="aui-composer-shell"]');
  const add = screen.getByRole("button", { name: "添加附件和功能" });
  expect(shell).toHaveAttribute("data-layout", "expanded");
  mounted.rerender(view(true));
  expect(shell).toHaveAttribute("data-layout", "compact");
  expect(screen.getByRole("button", { name: "添加附件和功能" })).toBe(add);
  fireEvent.click(screen.getByRole("button", { name: "结束任务" }));
  expect(stop).toHaveBeenCalledTimes(1);
  mounted.rerender(view(false));
  expect(shell).toHaveAttribute("data-layout", "expanded");
});

it("gives a text supplement the same action position as stopping generation", () => {
  const composer = (
    <Thread
      autoFocus={false}
      steerTarget={{ threadId: "thread", logicalTurnId: "turn", send: jest.fn() }}
    />
  );
  mockState.thread.isRunning = true;
  const view = render(composer);
  const stop = () => screen.queryByRole("button", { name: "停止生成" });
  const supplement = () => screen.queryByRole("button", { name: "补充指令" });
  expect(stop()).toBeVisible();
  expect(supplement()).not.toBeInTheDocument();

  mockState.composer.text = "继续复核";
  view.rerender(React.cloneElement(composer));
  expect(supplement()).toBeEnabled();
  expect(stop()).not.toBeInTheDocument();

  mockState.composer.text = "  ";
  view.rerender(React.cloneElement(composer));
  expect(stop()).toBeVisible();
  expect(supplement()).not.toBeInTheDocument();
  mockState.composer.text = "";
});

// These tests cover message presentation; real Lexical interaction is covered in Playwright.
jest.mock("@assistant-ui/react-lexical", () => ({ LexicalComposerInput: () => null }));
jest.mock("@/components/assistant-ui/elements/composer-trigger-popover.aui", () => ({ ComposerTriggerPopover: () => null }));
jest.mock("@/components/assistant-ui/elements/directive-text.aui", () => ({ createDirectiveText: () => () => null }));
