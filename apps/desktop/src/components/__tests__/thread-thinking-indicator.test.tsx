import { render } from "@testing-library/react";
import React, { type PropsWithChildren } from "react";

function mockNull() {
  return null;
}
function mockContainer({ children }: PropsWithChildren) {
  return <div>{children}</div>;
}

jest.mock("@/components/assistant-ui/elements/attachment.aui", () => ({
  ComposerAttachments: mockNull,
  UserMessageAttachments: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/conversation-map.aui", () => ({
  ConversationMapAui: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/model-selector.aui", () => ({
  ModelSelector: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/empty-state", () => ({
  EmptyState: mockContainer,
  EmptyStateGreeting: mockContainer,
}));
jest.mock("@/components/assistant-ui/elements/file", () => ({
  File: mockNull,
}));
jest.mock(
  "@/components/assistant-ui/elements/follow-up-suggestions.aui",
  () => ({ ThreadFollowupSuggestions: mockNull }),
);
jest.mock("@/components/assistant-ui/elements/image", () => ({
  Image: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/reasoning-panel.aui", () => ({
  StaticReasoningGroup: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/reasoning.aui", () => ({
  Reasoning: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/streaming-text.aui", () => ({
  StreamingTextPart: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/tool-fallback.aui", () => ({
  ToolFallback: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/tool-group.aui", () => ({
  ToolGroupRoot: mockContainer,
  ToolGroupContent: mockContainer,
  ToolGroupTrigger: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/todo-list", () => ({
  TodoListPopover: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/typing-indicator", () => ({
  TypingIndicator: mockNull,
}));
jest.mock("@/components/assistant-ui/elements/surfaces", () => ({
  ghostButton: "",
  inkButton: "",
  paper: "",
}));
jest.mock("@/components/ui/button", () => ({ Button: mockContainer }));
jest.mock("@/components/ui/skeleton", () => ({ Skeleton: mockNull }));
jest.mock("@lobehub/icons", () => ({ ModelIcon: mockNull }));

jest.mock("@assistant-ui/react", () => ({
  MessagePrimitive: {
    Root: ({ children, ...props }: PropsWithChildren) => (
      <div {...props}>{children}</div>
    ),
    Error: () => null,
  },
  ErrorPrimitive: { Root: () => null, Message: () => null },
  BranchPickerPrimitive: {
    Root: () => null,
    Previous: () => null,
    Next: () => null,
    Number: () => null,
    Count: () => null,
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
  },
}));

jest.mock("@/components/assistant-ui/elements/tooltip-icon-button", () => ({
  TooltipIconButton: () => null,
}));

import { AssistantMessageShell } from "@/components/assistant-ui/elements/thread.aui";

describe("AssistantMessageShell", () => {
  it("orders content, message-local status, and footer in normal flow", () => {
    const { container } = render(
      <AssistantMessageShell
        afterContent={<div data-slot="aui_assistant-thinking-status" />}
      >
        <div data-testid="content" />
      </AssistantMessageShell>,
    );
    const root = container.querySelector(
      '[data-slot="aui_assistant-message-root"]',
    )!;
    const content = root.querySelector(
      '[data-slot="aui_assistant-message-content"]',
    )!;
    const status = root.querySelector(
      '[data-slot="aui_assistant-thinking-status"]',
    )!;
    const footer = root.querySelector(
      '[data-slot="aui_assistant-message-footer"]',
    )!;
    expect(
      content.compareDocumentPosition(status) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      status.compareDocumentPosition(footer) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(status.closest('[data-slot="tool-timeline"]')).toBeNull();
    expect(status.className).not.toMatch(/fixed|sticky/);
  });
});
