import { render, screen } from "@testing-library/react";

import ConversationLayout from "@/app/(chat)/(conversation)/layout";

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      threads: { mainThreadId: "thread-1", threadItems: [] },
    }),
}));

jest.mock("@/components/MyAssistant", () => ({
  useOptionalAgentServerRuntime: () => undefined,
}));

describe("Conversation route layout", () => {
  test("provides a full-height conversation region and header", () => {
    render(
      <ConversationLayout>
        <div>Conversation child</div>
      </ConversationLayout>,
    );

    expect(screen.getByRole("region", { name: "对话区域" })).toContainElement(
      screen.getByRole("heading", { name: "新对话…" }),
    );
    expect(screen.getByText("Conversation child")).toBeInTheDocument();
  });
});
