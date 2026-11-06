import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";

type MessagePart = {
  type: string;
  text?: string;
  status?: { type: string };
  indices?: readonly number[];
};

let mockState = {
  thread: {
    isEmpty: true,
    isLoading: false,
    isDisabled: false,
    isRunning: false,
    messages: [],
    capabilities: { attachments: false, dictation: false },
  },
  threads: { isLoading: false },
  composer: { dictation: null },
  message: {
    role: "assistant" as const,
    composer: { isEditing: false },
    status: { type: "running" },
    parts: [] as MessagePart[],
  },
};

let mockGroupedPartsMode: "default" | "reasoning" = "default";
const mockEditAddAttachment = jest.fn().mockResolvedValue(undefined);
const mockSetRunConfig = jest.fn();
const mockViewportProps = jest.fn();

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

function MockThreadViewport({
  children,
  ...props
}: React.PropsWithChildren<Record<string, unknown>>) {
  mockViewportProps(props);
  const domProps = Object.fromEntries(
    Object.entries(props).filter(
      ([key]) => key !== "autoScroll" && key !== "turnAnchor",
    ),
  );
  return React.createElement("div", domProps, children);
}

function mockNull() {
  return null;
}

function MockBranchPickerRoot({
  children,
  hideWhenSingleBranch,
  ...props
}: React.PropsWithChildren<
  Record<string, unknown> & { hideWhenSingleBranch?: boolean }
>) {
  void hideWhenSingleBranch;
  return React.createElement("div", props, children);
}

function MockMessages({
  children,
}: {
  children?: (() => React.ReactNode) | React.ReactNode;
}) {
  if (mockGroupedPartsMode !== "reasoning") return null;
  return typeof children === "function" ? <>{children()}</> : null;
}

function MockGroupedParts({
  children,
}: {
  children: (info: {
    part: MessagePart;
    children: React.ReactNode;
  }) => React.ReactNode;
}) {
  if (mockGroupedPartsMode !== "reasoning") return null;

  return (
    <>
      {children({
        part: {
          type: "group-reasoning",
          status: { type: "running" },
          indices: [0, 1],
        },
        children: null,
      })}
    </>
  );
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
jest.mock("@/components/assistant-ui/elements/model-selector.aui", () => ({
  ModelSelector: () => <div data-testid="model-selector" />,
}));
jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: () => null,
  ReasoningContent: () => null,
  ReasoningRoot: ({ children }: React.PropsWithChildren) => (
    <div data-testid="official-reasoning-root">{children}</div>
  ),
  ReasoningText: () => null,
  ReasoningTrigger: () => null,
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
jest.mock("@assistant-ui/react-lexical", () => ({
  LexicalComposerInput: ({ submitMode, ...props }: Record<string, unknown>) => (
    <textarea {...props} data-submit-mode={submitMode} />
  ),
}));
jest.mock(
  "@/components/assistant-ui/elements/composer-trigger-popover.aui",
  () => ({
    ComposerTriggerPopover: ({
      items = [],
    }: {
      items?: { label: string }[];
    }) => <span>{items.map((item) => item.label).join(", ")}</span>,
  }),
);
jest.mock("@/components/assistant-ui/elements/directive-text.aui", () => ({
  createDirectiveText: () => mockNull,
}));

jest.mock("@assistant-ui/react", () => {
  const Primitive = mockPrimitive("div");
  const Button = mockPrimitive("button");
  const Input = mockPrimitive("textarea");
  return {
    ActionBarMorePrimitive: {
      Content: mockNull,
      Item: mockNull,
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
      Root: MockBranchPickerRoot,
    },
    ComposerPrimitive: {
      Unstable_TriggerPopoverRoot: Primitive,
      AddAttachment: Button,
      AttachmentDropzone: Primitive,
      Cancel: Button,
      Dictate: Button,
      Input,
      Root: Primitive,
      Send: Button,
      StopDictation: Button,
    },
    ErrorPrimitive: { Message: mockNull, Root: mockNull },
    MessagePrimitive: {
      Content: Primitive,
      Error: Primitive,
      GroupedParts: MockGroupedParts,
      Parts: Primitive,
      Root: Primitive,
    },
    ThreadPrimitive: {
      Cancel: Button,
      Messages: jest
        .requireActual<typeof import("react")>("react")
        .memo(MockMessages),
      Root: Primitive,
      ScrollToBottom: Button,
      Viewport: MockThreadViewport,
      ViewportFooter: Primitive,
    },
    groupPartByType: () => () => [],
    unstable_useMentionAdapter: ({ items }: { items: unknown[] }) => ({
      items,
    }),
    unstable_useTriggerPopoverRootContext: () => ({
      subscribeAria: () => () => {},
      getActiveAria: () => null,
    }),
    useAuiState: (selector: (state: typeof mockState) => unknown) =>
      selector(mockState),
    useAui: () => ({
      thread: { composer: () => ({ setRunConfig: mockSetRunConfig }) },
      message: () => ({
        composer: () => ({
          addAttachment: mockEditAddAttachment,
          setRunConfig: mockSetRunConfig,
        }),
      }),
    }),
  };
});

import { Thread } from "@/components/assistant-ui/elements/thread.aui";

it.each([true, false])(
  "replaces all composer interactions through the generic wrapper (empty=%s)",
  (isEmpty) => {
    mockState.thread.isEmpty = isEmpty;
    render(
      <Thread
        components={{
          ViewportFooterInteraction: () => <button>审批决定</button>,
          ComposerActionBarLeading: () => <button>权限选择</button>,
          ComposerFooter: () => <button>项目选择</button>,
        }}
      />,
    );
    expect(
      screen.getByRole("button", { name: "审批决定" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.queryByTestId("model-selector")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "权限选择" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "项目选择" }),
    ).not.toBeInTheDocument();
  },
);

describe("Thread generic composition", () => {
  test("composer gate and reference updates preserve the ordinary transcript render", () => {
    mockGroupedPartsMode = "reasoning";
    const AssistantMessage = jest.fn(() => <p>original response</p>);
    const components = { AssistantMessage };
    const view = render(<Thread components={components} skillItems={[]} />);
    expect(AssistantMessage).toHaveBeenCalledTimes(1);
    view.rerender(
      <Thread
        components={components}
        skillItems={[{ id: "new", type: "skill", label: "New skill" }]}
        sendDisabledReason="请选择项目"
      />,
    );
    expect(screen.getByRole("button", { name: "发送消息" })).toBeDisabled();
    expect(AssistantMessage).toHaveBeenCalledTimes(1);
  });
  test("an active edit composer keeps receiving current gate and reference inputs", () => {
    mockGroupedPartsMode = "reasoning";
    mockState.message.composer.isEditing = true;
    const view = render(<Thread sendDisabledReason="请选择项目" />);
    expect(screen.getByRole("button", { name: "Update" })).toBeDisabled();
    view.rerender(
      <Thread
        skillItems={[{ id: "new", type: "skill", label: "New skill" }]}
      />,
    );
    expect(screen.getByRole("button", { name: "Update" })).toBeEnabled();
    expect(screen.getByLabelText("编辑消息")).toHaveAttribute(
      "data-submit-mode",
      "enter",
    );
    const edit = document.querySelector(
      '[data-slot="aui-edit-composer-shell"]',
    )!;
    expect(
      within(edit as HTMLElement).getByText("New skill"),
    ).toBeInTheDocument();
  });
  test("keeps the footer interaction owner mounted when the transcript becomes nonempty", () => {
    const mounted = jest.fn();
    const unmounted = jest.fn();
    function Interaction({ children }: React.PropsWithChildren) {
      React.useEffect(() => {
        mounted();
        return unmounted;
      }, []);
      return <>{children}</>;
    }
    mockState.thread.isEmpty = true;
    const components = { ViewportFooterInteraction: Interaction };
    const view = render(<Thread components={components} />);
    mockState = {
      ...mockState,
      thread: { ...mockState.thread, isEmpty: false },
    };
    view.rerender(<Thread components={components} />);
    expect(mounted).toHaveBeenCalledTimes(1);
    expect(unmounted).not.toHaveBeenCalled();
  });
  beforeEach(() => {
    mockGroupedPartsMode = "default";
    mockViewportProps.mockClear();
    mockState = {
      thread: {
        isEmpty: true,
        isLoading: false,
        isDisabled: false,
        isRunning: false,
        messages: [],
        capabilities: { attachments: false, dictation: false },
      },
      threads: { isLoading: false },
      composer: { dictation: null },
      message: {
        role: "assistant",
        composer: { isEditing: false },
        status: { type: "running" },
        parts: [],
      },
    };
  });

  test("auto-follows output at the bottom while preserving the top turn anchor", () => {
    render(<Thread autoFocus={false} />);

    expect(mockViewportProps).toHaveBeenCalledWith(
      expect.objectContaining({ autoScroll: true, turnAnchor: "top" }),
    );
  });
  test("renders unanchored run activity in the transcript before the composer footer", () => {
    render(
      <Thread
        components={{
          TranscriptFooter: ({ label }: { label: string }) => <p>{label}</p>,
          TranscriptFooterProps: { label: "run failure owner" },
        }}
      />,
    );
    const activity = screen.getByText("run failure owner");
    const group = document.querySelector('[data-slot="aui_message-group"]');
    const footer = document.querySelector(".aui-thread-viewport-footer");
    expect(group).toContainElement(activity);
    expect(footer).not.toContainElement(activity);
    expect(activity.compareDocumentPosition(footer!)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });

  test("renders the workspace footer below the empty-thread composer only", () => {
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
    expect(
      composerFooter.closest(".aui-composer-root"),
    ).not.toBeInTheDocument();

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
  test("editing uses the same send gate as the main draft", () => {
    mockGroupedPartsMode = "reasoning";
    mockState.message.composer.isEditing = true;
    render(<Thread sendDisabledReason="请选择项目" />);
    expect(screen.getByLabelText("编辑消息")).toHaveAttribute(
      "data-submit-mode",
      "none",
    );
    expect(screen.getByLabelText("消息输入框")).toHaveAttribute(
      "data-submit-mode",
      "none",
    );
    expect(screen.getByRole("button", { name: "Update" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "发送消息" })).toBeDisabled();
  });

  test("mixed file paste targets the editing message composer exactly once", () => {
    mockGroupedPartsMode = "reasoning";
    mockState.message.composer.isEditing = true;
    mockEditAddAttachment.mockClear();
    render(<Thread />);
    const file = new File(["original"], "edit.txt", { type: "text/plain" });
    fireEvent.paste(screen.getByLabelText("编辑消息"), {
      clipboardData: { files: [file], getData: () => "keep text" },
    });
    expect(mockEditAddAttachment).toHaveBeenCalledTimes(1);
    expect(mockEditAddAttachment).toHaveBeenCalledWith(file);
  });

  test("keeps the disabled send reason out of the composer layout", () => {
    render(<Thread sendDisabledReason="发送前请选择一个项目。" />);

    const input = screen.getByRole("textbox", { name: "消息输入框" });
    const send = screen.getByRole("button", { name: "发送消息" });
    expect(input).not.toBeDisabled();
    expect(send).toBeDisabled();
    expect(input).toHaveAttribute("data-submit-mode", "none");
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

  test("reserves the attachment slot before the leading action and model selector", () => {
    const view = render(
      <Thread
        modelSelection={{
          selection: {
            model: "deepseek:deepseek-flash",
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
    const attachmentSlot = document.querySelector<HTMLElement>(
      '[data-slot="aui-composer-attachment-slot"]',
    );
    expect(attachmentSlot).toBeInTheDocument();
    expect(
      attachmentSlot?.compareDocumentPosition(
        screen.getByTestId("leading-action"),
      ),
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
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

  test("keeps the model selector before dictation and send on the right", () => {
    mockState.thread.capabilities = { attachments: false, dictation: true };

    render(
      <Thread
        modelSelection={{
          selection: {
            model: "deepseek:deepseek-flash",
            reasoningEffort: "high",
          },
          setSelection: jest.fn(),
        }}
      />,
    );

    const model = screen.getByTestId("model-selector");
    const dictation = screen.getByRole("button", { name: "开始语音输入" });
    const send = screen.getByRole("button", { name: "发送消息" });
    expect(model.compareDocumentPosition(dictation)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(dictation.compareDocumentPosition(send)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });

  test("routes grouped reasoning through official Reasoning composition", () => {
    mockGroupedPartsMode = "reasoning";
    mockState = {
      ...mockState,
      thread: { ...mockState.thread, isEmpty: false },
      message: {
        ...mockState.message,
        parts: [
          { type: "reasoning", text: "第一步", status: { type: "complete" } },
          { type: "reasoning", text: "第二步", status: { type: "running" } },
        ],
      },
    };

    render(<Thread autoFocus={false} />);

    expect(screen.getByTestId("official-reasoning-root")).toBeInTheDocument();
  });
});
