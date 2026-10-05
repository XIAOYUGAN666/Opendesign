import { render, screen } from "@testing-library/react";

import ConversationLayout from "@/app/(chat)/(conversation)/layout";

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: { isEmpty: true },
      threads: { mainThreadId: "thread-1", threadItems: [] },
    }),
}));

jest.mock("@/components/MyAssistant", () => ({
  useOptionalAgentServerRuntime: () => ({ state: { phase: "ready" } }),
  useOptionalWorkspaceExecutionRuntime: () => null,
}));

describe("Conversation route layout", () => {
  test("provides a full-height conversation region without an empty-thread header", () => {
    render(
      <ConversationLayout>
        <div>Conversation child</div>
      </ConversationLayout>,
    );

    expect(
      screen.getByRole("region", { name: "对话区域" }),
    ).not.toContainElement(screen.queryByRole("banner"));
    expect(screen.getByText("Conversation child")).toBeInTheDocument();
  });
});
