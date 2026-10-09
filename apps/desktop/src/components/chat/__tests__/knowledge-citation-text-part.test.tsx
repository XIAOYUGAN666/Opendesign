import { render, screen } from "@testing-library/react";

let mockMessage = { id: "answer", parts: [] as unknown[] };
jest.mock("@assistant-ui/react", () => ({
  makeAssistantDataUI: () => () => null,
  useAuiState: (selector: (s: unknown) => unknown) =>
    selector({ message: mockMessage }),
}));
jest.mock("@/components/assistant-ui/elements/markdown-text", () => ({
  MarkdownText: () => <div>原始回答</div>,
}));
import { KnowledgeCitationTextPart } from "@/components/chat/knowledge-citation-text-part";

const task = {
  type: "tool-call",
  toolName: "task",
  toolCallId: "task-1",
  args: { description: "验证证据", subagent_type: "knowledge-researcher" },
};
const part = {
  type: "text",
  text: "原始回答",
  status: { type: "running" },
} as const;
describe("same-message knowledge answer gate", () => {
  beforeEach(() => {
    mockMessage = { id: "answer", parts: [] };
  });
  it("allows ordinary replies without a knowledge task", () => {
    render(<KnowledgeCitationTextPart {...part} />);
    expect(screen.getByText("原始回答")).toBeVisible();
  });
  it("holds unverified streamed conclusions and fails closed once settled", () => {
    mockMessage.parts = [task];
    const view = render(<KnowledgeCitationTextPart {...part} />);
    expect(
      screen.getByText("正在验证知识库引用，暂不展示结论。"),
    ).toBeVisible();
    expect(screen.queryByText("原始回答")).not.toBeInTheDocument();
    view.rerender(
      <KnowledgeCitationTextPart {...part} status={{ type: "complete" }} />,
    );
    expect(
      screen.getByText("无法验证知识库引用，暂不提供结论。"),
    ).toBeVisible();
  });
  it("rejects ambiguous multiple knowledge tasks", () => {
    mockMessage.parts = [task, { ...task, toolCallId: "task-2" }];
    render(<KnowledgeCitationTextPart {...part} />);
    expect(
      screen.getByText("无法验证知识库引用，暂不提供结论。"),
    ).toBeVisible();
  });
});
