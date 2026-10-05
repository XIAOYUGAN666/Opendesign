import userEvent from "@testing-library/user-event";
import { render, screen } from "@testing-library/react";

import ChatLayout from "@/app/(chat)/layout";
import ConversationLayout from "@/app/(chat)/(conversation)/layout";
import { ARTIFACT_VISIBILITY_STORAGE_KEY } from "@/lib/chat/artifact-visibility-preference";

let mockThreadIsEmpty = false;
let mockRuntimePhase = "ready";

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: { isEmpty: mockThreadIsEmpty },
      threads: { mainThreadId: "thread-1", threadItems: [] },
    }),
}));

jest.mock("@/components/MyAssistant", () => ({
  useOptionalAgentServerRuntime: () => ({ state: { phase: mockRuntimePhase } }),
  useOptionalWorkspaceExecutionRuntime: () => null,
}));

describe("Chat route layout", () => {
  beforeEach(() => {
    mockThreadIsEmpty = false;
    mockRuntimePhase = "ready";
    window.localStorage.clear();
  });

  test("does not render the artifact region before the agent server runtime is ready", () => {
    mockRuntimePhase = "booting";

    render(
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

  test("does not render the artifact region for a new empty conversation", () => {
    mockThreadIsEmpty = true;

    render(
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

  test("defaults to collapsed artifact region and toggles from conversation header", async () => {
    const user = userEvent.setup();

    render(
      <ChatLayout artifact={<aside aria-label="产物区域">Artifact slot</aside>}>
        <ConversationLayout>
          <section>Conversation slot</section>
        </ConversationLayout>
      </ChatLayout>,
    );

    expect(screen.getByText("Conversation slot")).toBeInTheDocument();
    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("separator", { name: "调整对话与产物区域宽度" }),
    ).not.toBeInTheDocument();

    const openButton = screen.getByRole("button", { name: "打开产物区域" });
    await user.click(openButton);

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("separator", { name: "调整对话与产物区域宽度" }),
    ).toBeInTheDocument();

    const closeButton = screen.getByRole("button", { name: "收起产物区域" });
    await user.click(closeButton);

    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
  });

  test("keeps both page regions within complementary width constraints when open", async () => {
    const user = userEvent.setup();

    render(
      <ChatLayout artifact={<aside aria-label="产物区域">Artifact slot</aside>}>
        <ConversationLayout>
          <section>Conversation slot</section>
        </ConversationLayout>
      </ChatLayout>,
    );

    await user.click(screen.getByRole("button", { name: "打开产物区域" }));

    const panels = document.querySelectorAll('[data-slot="resizable-panel"]');

    expect(panels).toHaveLength(2);
    expect(panels[0]).toHaveAttribute("data-default-size", "70%");
    expect(panels[0]).toHaveAttribute("data-min-size", "40%");
    expect(panels[0]).toHaveAttribute("data-max-size", "80%");
    expect(panels[1]).toHaveAttribute("data-default-size", "30%");
    expect(panels[1]).toHaveAttribute("data-min-size", "20%");
    expect(panels[1]).toHaveAttribute("data-max-size", "60%");
  });

  test("restores persisted per-thread open state from localStorage", () => {
    window.localStorage.setItem(
      ARTIFACT_VISIBILITY_STORAGE_KEY,
      JSON.stringify({ "thread-1": true }),
    );

    render(
      <ChatLayout artifact={<aside aria-label="产物区域">Artifact slot</aside>}>
        <ConversationLayout>
          <section>Conversation slot</section>
        </ConversationLayout>
      </ChatLayout>,
    );

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "收起产物区域" }),
    ).toBeInTheDocument();
    expect(
      document.querySelectorAll('[data-slot="resizable-panel"]'),
    ).toHaveLength(2);
  });
});
