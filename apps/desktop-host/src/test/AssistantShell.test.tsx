import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AssistantShell } from "../assistant/AssistantShell";
import { FontProvider } from "../fonts/FontProvider";
import { AppNavigationProvider } from "../navigation/AppNavigation";
import { ThemeProvider } from "../theme/ThemeProvider";

const mocks = vi.hoisted(() => ({
  window: {
    minimize: vi.fn(),
    toggleMaximize: vi.fn(),
    close: vi.fn(),
  },
  switchToNewThread: vi.fn(),
}));

vi.mock("@tauri-apps/api/window", () => ({
  getCurrentWindow: () => mocks.window,
}));

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@assistant-ui/react")>();
  return {
    ...actual,
    useAui: () => ({
      threads: () => ({
        switchToNewThread: mocks.switchToNewThread,
        switchToThread: vi.fn(),
      }),
    }),
    useAuiState: (selector: (state: unknown) => unknown) =>
      selector({ threads: { mainThreadId: "thread-main" } }),
  };
});

vi.mock("@/components/assistant-ui/thread-list", () => ({
  ThreadList: () => <nav aria-label="会话列表" />,
}));

vi.mock("@/assistant/ThreadView", () => ({
  ThreadView: ({ composerToolbar }: { composerToolbar?: React.ReactNode }) => (
    <section aria-label="智能体线程">{composerToolbar}</section>
  ),
}));

vi.mock("@/assistant/todoList/DeepAgentTodoList", () => ({
  DeepAgentTodoList: () => <aside aria-label="任务进度" />,
}));

vi.mock("@/mcp/McpServerManagerProvider", () => ({
  useMcpServerManager: () => ({
    catalog: [
      {
        id: "dlubal-rfem-mcp_server",
        name: "Dlubal RFEM",
        version: "0.2.0",
        description: "RFEM plugin",
        kind: "mcp",
        installState: "not_installed",
      },
    ],
    isLoading: false,
    isMutating: false,
    mutatingServerId: null,
    error: null,
    installServer: vi.fn(),
    startServer: vi.fn(),
    stopServer: vi.fn(),
    refreshHealth: vi.fn(),
    visibleToolsForServer: () => [],
    logsForServer: () => [],
    refreshLogs: vi.fn(),
    clearLogs: vi.fn(),
    refreshTools: vi.fn(),
    setToolVisibility: vi.fn(),
    reload: vi.fn(),
    serverById: () => null,
    statusForPlugin: () => "not_installed",
  }),
}));

describe("AssistantShell", () => {
  it("switches between chat and connector workspace while preserving shell controls", async () => {
    const user = userEvent.setup();
    render(
      <ThemeProvider>
        <FontProvider>
          <AppNavigationProvider>
            <AssistantShell composerToolbar={<div>MCP 工具</div>} />
          </AppNavigationProvider>
        </FontProvider>
      </ThemeProvider>,
    );

    expect(screen.getByRole("banner", { name: "窗口控制栏" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "主导航" })).toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "连接器目录" }),
    ).not.toBeInTheDocument();
    expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();
    expect(screen.getByText("MCP 工具")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "设置" }));
    expect(screen.getByRole("dialog", { name: "设置" })).toBeInTheDocument();
    expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "关闭设置" }));
    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "设置" })).toHaveFocus(),
    );

    await user.click(screen.getByRole("button", { name: "连接器" }));

    expect(screen.getByRole("navigation", { name: "连接器目录" })).toBeInTheDocument();
    expect(screen.getByRole("main", { name: "连接器详情" })).toBeInTheDocument();

    const sidebarShell = document.querySelector(
      '[data-slot="primary-sidebar-shell"]',
    );
    expect(sidebarShell).toHaveAttribute("data-state", "open");
    expect(sidebarShell).toHaveClass(
      "w-[var(--primary-sidebar-width)]",
      "transition-[width]",
      "duration-[220ms]",
      "ease-[cubic-bezier(0.22,1,0.36,1)]",
    );

    await user.click(screen.getByRole("button", { name: "折叠侧栏" }));

    expect(sidebarShell).toHaveAttribute("data-state", "closed");
    expect(sidebarShell).toHaveAttribute("aria-hidden", "true");
    expect(sidebarShell).toHaveClass("w-0", "pointer-events-none");
    expect(
      screen.getByRole("navigation", { name: "主导航", hidden: true }),
    ).toBeInTheDocument();
    expect(screen.getByRole("main", { name: "连接器详情" })).toBeInTheDocument();
  });
});
