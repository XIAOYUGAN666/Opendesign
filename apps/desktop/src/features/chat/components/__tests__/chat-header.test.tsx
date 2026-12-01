import userEvent from "@testing-library/user-event";
import { render as baseRender, screen } from "@testing-library/react";

import { ChatHeader } from "@/features/chat/components/chat-header";

const mockUseAuiState = jest.fn();
const mockUseOptionalAgentServerRuntime = jest.fn();
const mockUseOptionalWorkspaceExecutionRuntime = jest.fn();
const mockUseThreadLoading = jest.fn();
jest.mock("@/features/chat/components/thread-loading-context", () => ({
  useThreadLoading: () => mockUseThreadLoading(),
}));

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    mockUseAuiState(selector),
}));

jest.mock("@/lib/backend/lifecycle/agent-runtime", () => ({
  useOptionalAgentServerRuntime: () => mockUseOptionalAgentServerRuntime(),
}));
jest.mock("@/features/workspaces/runtime", () => ({
  useOptionalWorkspaceExecutionRuntime: () =>
    mockUseOptionalWorkspaceExecutionRuntime(),
}));

jest.mock("@/features/chat/components/task-presentation", () => ({
  SubagentSelector: () => null,
}));
import { SidePanelProvider } from "@/features/chat/components/sidepanel/sidepanel-context";
const render = (ui: React.ReactNode) =>
  baseRender(<SidePanelProvider>{ui}</SidePanelProvider>);
describe("ChatHeader", () => {
  beforeEach(() => {
    mockUseThreadLoading.mockReturnValue(null);
    mockUseAuiState.mockReset();
    mockUseOptionalAgentServerRuntime.mockReturnValue({
      state: { phase: "ready" },
    });
    mockUseOptionalWorkspaceExecutionRuntime.mockReturnValue(undefined);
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
    render(<ChatHeader />);

    expect(screen.getByRole("banner")).toContainElement(
      screen.getByRole("heading", { name: "结构设计审查" }),
    );
    expect(screen.getByRole("banner")).toHaveClass("h-12");

    const toggle = screen.getByRole("button", { name: "打开右侧栏" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    expect(toggle.querySelector("svg")).toBeInTheDocument();

    await user.click(toggle);

    expect(screen.getByRole("button", { name: "收起右侧栏" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  test.each(["loading", "failed"])(
    "hides the previous title during %s",
    (phase) => {
      mockUseThreadLoading.mockReturnValue({ state: { phase } });
      render(<ChatHeader />);
      expect(screen.queryByRole("banner")).not.toBeInTheDocument();
    },
  );

  test("shows the current title once thread loading is ready", () => {
    mockUseThreadLoading.mockReturnValue({ state: { phase: "ready" } });
    render(<ChatHeader />);
    expect(screen.getByRole("heading", { name: "结构设计审查" })).toBeVisible();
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

    render(<ChatHeader />);

    expect(screen.queryByRole("banner")).not.toBeInTheDocument();
  });

  test("does not render a header before the runtime is ready", () => {
    mockUseOptionalAgentServerRuntime.mockReturnValue({
      state: { phase: "loading" },
    });

    render(<ChatHeader />);

    expect(screen.queryByRole("banner")).not.toBeInTheDocument();
    expect(mockUseAuiState).not.toHaveBeenCalled();
  });

  test.each([
    "SANDBOX_RECOVERY_REQUIRED",
    "SANDBOX_CLEANUP_REQUIRED",
    "SANDBOX_SESSION_LOST",
  ])("does not render controls for internal sandbox state %s", (reason) => {
    mockUseOptionalWorkspaceExecutionRuntime.mockReturnValue({
      state: {
        readiness: { ready: false, reason, changeSetId: null },
      },
    });

    render(<ChatHeader />);

    expect(
      screen.queryByText(/远程工作|远程环境|失效任务/u),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /清理|恢复远程|放弃失效/u }),
    ).not.toBeInTheDocument();
  });

  test("keeps the same-Thread conflict action", () => {
    mockUseOptionalWorkspaceExecutionRuntime.mockReturnValue({
      state: {
        readiness: {
          ready: false,
          reason: "WORKSPACE_SYNC_CONFLICT",
          changeSetId: "44444444-4444-4444-8444-444444444444",
        },
      },
      exportChangeSet: jest.fn(async () => undefined),
      abandonChangeSet: jest.fn(async () => undefined),
    });

    render(<ChatHeader />);

    expect(
      screen.getByRole("button", { name: "查看更改" }),
    ).toBeInTheDocument();
  });
});
