import userEvent from "@testing-library/user-event";
import { render, screen } from "@testing-library/react";

import { ConversationHeader } from "@/components/chat/conversation/conversation-header";

const mockUseAuiState = jest.fn();
const mockUseOptionalAgentServerRuntime = jest.fn();

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    mockUseAuiState(selector),
}));

jest.mock("@/components/MyAssistant", () => ({
  useOptionalAgentServerRuntime: () => mockUseOptionalAgentServerRuntime(),
}));

describe("ConversationHeader", () => {
  beforeEach(() => {
    mockUseAuiState.mockReset();
    mockUseOptionalAgentServerRuntime.mockReturnValue({
      state: { phase: "ready" },
    });
    mockUseAuiState.mockImplementation((selector) =>
      selector({
        thread: { isEmpty: false },
        threads: {
          mainThreadId: "thread-1",
          threadItems: [{ id: "thread-1", title: "结构设计审查" }],
        },
      }),
    );
  });

  test("renders the active thread title and toggles the artifact pane", async () => {
    const user = userEvent.setup();
    render(<ConversationHeader />);

    expect(screen.getByRole("banner")).toContainElement(
      screen.getByRole("heading", { name: "结构设计审查" }),
    );
    expect(screen.getByRole("banner")).toHaveClass("h-12");

    const toggle = screen.getByRole("button", { name: "收起产物区域" });
    expect(toggle).toHaveAttribute("aria-pressed", "true");
    expect(toggle.querySelector("svg")).toBeInTheDocument();

    await user.click(toggle);

    expect(
      screen.getByRole("button", { name: "打开产物区域" }),
    ).toHaveAttribute("aria-pressed", "false");
  });

  test("does not render a header for an empty thread", () => {
    mockUseAuiState.mockImplementation((selector) =>
      selector({
        thread: { isEmpty: true },
        threads: {
          mainThreadId: "thread-1",
          threadItems: [{ id: "thread-1", title: "新对话…" }],
        },
      }),
    );

    render(<ConversationHeader />);

    expect(screen.queryByRole("banner")).not.toBeInTheDocument();
  });

  test("does not render a header before the runtime is ready", () => {
    mockUseOptionalAgentServerRuntime.mockReturnValue({
      state: { phase: "loading" },
    });

    render(<ConversationHeader />);

    expect(screen.queryByRole("banner")).not.toBeInTheDocument();
    expect(mockUseAuiState).not.toHaveBeenCalled();
  });
});
