import { render, screen } from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  useAuiState,
  useExternalStoreRuntime,
  type ThreadMessage,
} from "@assistant-ui/react";
import { Thread } from "@/components/assistant-ui/elements/thread.aui";

// Lexical is ESM-only in the current Jest environment; this test never mounts a composer.
jest.mock("@assistant-ui/react-lexical", () => ({ LexicalComposerInput: () => null }));
jest.mock("@lobehub/icons", () => ({ ModelIcon: () => null }));

const renderAssistant = jest.fn();
function Assistant() {
  const content = useAuiState((s) => s.message.content);
  renderAssistant();
  return <p>{content.map((part) => part.type === "text" ? part.text : "").join("")}</p>;
}
const components = {
  AssistantMessage: Assistant,
  ViewportFooterInteraction: () => null,
};
function Scope({ messages, reason }: { messages: ThreadMessage[]; reason?: string }) {
  const runtime = useExternalStoreRuntime({ messages, onNew: async () => {} });
  return <AssistantRuntimeProvider runtime={runtime}>
    <Thread components={components} sendDisabledReason={reason} />
  </AssistantRuntimeProvider>;
}
function message(text: string): ThreadMessage {
  return {
    id: "original", role: "assistant", content: [{ type: "text", text }],
    createdAt: new Date(0), status: { type: "complete", reason: "stop" },
    metadata: { unstable_state: null, unstable_annotations: [], unstable_data: [], steps: [], custom: {} },
  };
}
it("official Messages preserves ordinary rows across gate updates and still receives changed message content", () => {
  renderAssistant.mockClear();
  const messages = [message("original response")];
  const view = render(<Scope messages={messages} />);
  expect(screen.getByText("original response")).toBeVisible();
  const renders = renderAssistant.mock.calls.length;
  view.rerender(<Scope messages={messages} reason="请选择项目" />);
  expect(renderAssistant).toHaveBeenCalledTimes(renders);
  view.rerender(<Scope messages={[message("streamed response")]} reason="请选择项目" />);
  expect(screen.getByText("streamed response")).toBeVisible();
  expect(screen.queryByText("original response")).not.toBeInTheDocument();
  expect(renderAssistant.mock.calls.length).toBeGreaterThan(renders);
});
