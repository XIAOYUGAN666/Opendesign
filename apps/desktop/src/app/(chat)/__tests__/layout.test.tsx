import userEvent from "@testing-library/user-event";
import { render, screen } from "@testing-library/react";

import ChatLayout from "@/app/(chat)/layout";
import { SIDEPANEL_VISIBILITY_STORAGE_KEY } from "@/features/chat/sidepanel-visibility-preference";

let mockThreadIsEmpty = false;
let mockRuntimePhase = "ready";

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: { isEmpty: mockThreadIsEmpty },
      threads: { mainThreadId: "thread-1", threadItems: [] },
    }),
}));

jest.mock("@/lib/backend/lifecycle/agent-runtime", () => ({
  useOptionalAgentServerRuntime: () => ({ state: { phase: mockRuntimePhase } }),
}));
jest.mock("@/features/workspaces/runtime", () => ({
  useOptionalWorkspaceExecutionRuntime: () => null,
}));

jest.mock("@/features/chat/components/task-presentation", () => ({
  SubagentSelector: () => null,
  TaskPresentationProvider: ({ children }: { children: React.ReactNode }) =>
    children,
}));
describe("Chat route layout", () => {
  beforeEach(() => {
    mockThreadIsEmpty = false;
    mockRuntimePhase = "ready";
    window.localStorage.clear();
  });

  test("provides a full-height chat region without an empty-thread header", () => {
    mockThreadIsEmpty = true;

    render(
      <ChatLayout sidepanel={<aside>Side panel slot</aside>}>
        <div>Chat child</div>
      </ChatLayout>,
    );

    const region = screen.getByRole("region", { name: "对话区域" });
    expect(region).toHaveClass("flex", "h-full", "min-h-0", "flex-col");
    expect(region).not.toContainElement(screen.queryByRole("banner"));
    expect(region).toContainElement(screen.getByText("Chat child"));
  });

  test("does not render the artifact region before the agent server runtime is ready", () => {
    mockRuntimePhase = "booting";

    render(
      <ChatLayout sidepanel={<aside>Artifact slot</aside>}>
        <section>Chat slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Chat slot")).toBeInTheDocument();
    expect(screen.queryByText("Artifact slot")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("separator", { name: "调整对话与右侧栏宽度" }),
    ).not.toBeInTheDocument();
    expect(
      document.querySelectorAll('[data-slot="resizable-panel"]'),
    ).toHaveLength(1);
  });

  test("does not render the artifact region for a new empty chat", () => {
    mockThreadIsEmpty = true;

    render(
      <ChatLayout sidepanel={<aside>Artifact slot</aside>}>
        <section>Chat slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Chat slot")).toBeInTheDocument();
    expect(screen.queryByText("Artifact slot")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("separator", { name: "调整对话与右侧栏宽度" }),
    ).not.toBeInTheDocument();
    expect(
      document.querySelectorAll('[data-slot="resizable-panel"]'),
    ).toHaveLength(1);
  });

  test("defaults to collapsed artifact region and toggles from chat header", async () => {
    const user = userEvent.setup();

    render(
      <ChatLayout
        sidepanel={<aside aria-label="产物区域">Artifact slot</aside>}
      >
        <section>Chat slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Chat slot")).toBeInTheDocument();
    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("separator", { name: "调整对话与右侧栏宽度" }),
    ).not.toBeInTheDocument();

    const openButton = screen.getByRole("button", { name: "打开右侧栏" });
    await user.click(openButton);

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("separator", { name: "调整对话与右侧栏宽度" }),
    ).toBeInTheDocument();

    const closeButton = screen.getByRole("button", { name: "收起右侧栏" });
    await user.click(closeButton);

    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
  });

  test("keeps both page regions within complementary width constraints when open", async () => {
    const user = userEvent.setup();

    render(
      <ChatLayout
        sidepanel={<aside aria-label="产物区域">Artifact slot</aside>}
      >
        <section>Chat slot</section>
      </ChatLayout>,
    );

    await user.click(screen.getByRole("button", { name: "打开右侧栏" }));

    const panels = document.querySelectorAll('[data-slot="resizable-panel"]');

    expect(panels).toHaveLength(2);
    expect(panels[0]).toHaveAttribute("data-default-size", "60%");
    expect(panels[0]).toHaveAttribute("data-min-size", "24rem");
    expect(panels[1]).toHaveAttribute("data-default-size", "40%");
    expect(panels[1]).toHaveAttribute("data-min-size", "22rem");
  });

  test("restores persisted per-thread open state from localStorage", () => {
    window.localStorage.setItem(
      SIDEPANEL_VISIBILITY_STORAGE_KEY,
      JSON.stringify({ [JSON.stringify(["default|agent", "thread-1"])]: true }),
    );

    render(
      <ChatLayout
        sidepanel={<aside aria-label="产物区域">Artifact slot</aside>}
      >
        <section>Chat slot</section>
      </ChatLayout>,
    );

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "收起右侧栏" }),
    ).toBeInTheDocument();
    expect(
      document.querySelectorAll('[data-slot="resizable-panel"]'),
    ).toHaveLength(2);
  });
});
