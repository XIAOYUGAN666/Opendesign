import userEvent from "@testing-library/user-event";
import { render, screen } from "@testing-library/react";

import ChatLayout from "@/app/(chat)/layout";
import ConversationLayout from "@/app/(chat)/(conversation)/layout";

let mockThreadIsEmpty = false;

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: { isEmpty: mockThreadIsEmpty },
      threads: { mainThreadId: "thread-1", threadItems: [] },
    }),
}));

jest.mock("@/components/MyAssistant", () => ({
  useOptionalAgentServerRuntime: () => ({ state: { phase: "ready" } }),
  useOptionalProjectExecutionRuntime: () => null,
}));

describe("Chat route layout", () => {
  beforeEach(() => {
    mockThreadIsEmpty = false;
  });

  test("renders conversation and artifact slots side by side", () => {
    render(
      <ChatLayout artifact={<aside>Artifact slot</aside>}>
        <section>Conversation slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Conversation slot")).toBeInTheDocument();
    expect(screen.getByText("Artifact slot")).toBeInTheDocument();
    expect(
      screen.getByRole("separator", { name: "调整对话与产物区域宽度" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(document.querySelector("[data-remembered-width]")).toBeNull();
    expect(document.querySelector('[data-layout="overlay"]')).toBeNull();
  });

  test("does not render the artifact region for a new empty conversation", () => {
    const { rerender } = render(
      <ChatLayout artifact={<aside>Artifact slot</aside>}>
        <section>Conversation slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Artifact slot")).toBeInTheDocument();

    mockThreadIsEmpty = true;
    rerender(
      <ChatLayout artifact={<aside>Artifact slot</aside>}>
        <section>Conversation slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Conversation slot")).toBeInTheDocument();
    expect(screen.queryByText("Artifact slot")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("separator", { name: "调整对话与产物区域宽度" }),
    ).not.toBeInTheDocument();
    expect(
      document.querySelectorAll('[data-slot="resizable-panel"]'),
    ).toHaveLength(1);
  });

  test("keeps both page regions within complementary width constraints", () => {
    render(
      <ChatLayout artifact={<aside>Artifact slot</aside>}>
        <section>Conversation slot</section>
      </ChatLayout>,
    );

    const panels = document.querySelectorAll('[data-slot="resizable-panel"]');

    expect(panels).toHaveLength(2);
    expect(panels[0]).toHaveAttribute("data-default-size", "70%");
    expect(panels[0]).toHaveAttribute("data-min-size", "40%");
    expect(panels[0]).toHaveAttribute("data-max-size", "80%");
    expect(panels[1]).toHaveAttribute("data-default-size", "30%");
    expect(panels[1]).toHaveAttribute("data-min-size", "20%");
    expect(panels[1]).toHaveAttribute("data-max-size", "60%");
  });

  test("toggles the artifact slot from the conversation header", async () => {
    const user = userEvent.setup();

    render(
      <ChatLayout artifact={<aside aria-label="产物区域">Artifact slot</aside>}>
        <ConversationLayout>
          <section>Conversation slot</section>
        </ConversationLayout>
      </ChatLayout>,
    );

    await user.click(screen.getByRole("button", { name: "收起产物区域" }));
    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "打开产物区域" }));
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
  });
});
