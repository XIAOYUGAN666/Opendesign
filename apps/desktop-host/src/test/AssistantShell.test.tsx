import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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

vi.mock("@/assistant/runStatus/DeepAgentProgressSection", () => ({
  DeepAgentProgressSection: () => <section aria-label="Progress 内容" />,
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

const originalResizeObserver = globalThis.ResizeObserver;
let resizeObserverCallback: ResizeObserverCallback | undefined;

class ControlledResizeObserver {
  constructor(callback: ResizeObserverCallback) {
    resizeObserverCallback = callback;
  }
  observe() {}
  unobserve() {}
  disconnect() {}
}

function emitWorkspaceWidth(width: number) {
  const workspace = document.querySelector('[data-slot="chat-workspace"]');
  if (!(workspace instanceof HTMLElement) || !resizeObserverCallback) {
    throw new Error("Chat workspace observer is not ready");
  }
  act(() => {
    resizeObserverCallback?.(
      [
        {
          target: workspace,
          contentRect: { width } as DOMRectReadOnly,
        } as ResizeObserverEntry,
      ],
      {} as ResizeObserver,
    );
  });
}

function renderShell() {
  return render(
    <ThemeProvider>
      <FontProvider>
        <AppNavigationProvider>
          <AssistantShell composerToolbar={<div>MCP 工具</div>} />
        </AppNavigationProvider>
      </FontProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  resizeObserverCallback = undefined;
  Object.assign(globalThis, { ResizeObserver: ControlledResizeObserver });
});

afterEach(() => {
  Object.assign(globalThis, { ResizeObserver: originalResizeObserver });
});

describe("AssistantShell", () => {
  it("switches between chat and connector workspace while preserving shell controls", async () => {
    const user = userEvent.setup();
    renderShell();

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

  it("pushes the thread when the right panel is toggled", async () => {
    const user = userEvent.setup();
    renderShell();

    const toggle = screen.getByRole("button", { name: "展开任务状态栏" });
    expect(toggle.closest('[data-slot="chat-workspace"]')).toBeInTheDocument();
    expect(toggle.closest("header")).not.toBeInTheDocument();
    expect(toggle).toHaveAttribute("aria-controls", "run-status-panel");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveClass("absolute", "right-3", "top-3");

    const shell = document.querySelector('[data-slot="run-status-panel-shell"]');
    expect(shell).toHaveAttribute("data-state", "closed");
    expect(shell).toHaveClass("w-0");

    await user.click(toggle);
    expect(shell).toHaveAttribute("data-state", "open");
    expect(shell).toHaveClass("w-[var(--run-status-panel-width)]");
    expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "折叠任务状态栏" }));
    expect(shell).toHaveAttribute("data-state", "closed");
  });

  it("hides on plugin surfaces and restores the renderer-session open state", async () => {
    const user = userEvent.setup();
    renderShell();
    await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));
    await user.click(screen.getByRole("button", { name: "连接器" }));

    expect(screen.queryByRole("button", { name: /任务状态栏/ })).not.toBeInTheDocument();
    expect(document.querySelector('[data-slot="run-status-panel-shell"]')).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "新建任务" }));
    expect(screen.getByRole("button", { name: "折叠任务状态栏" })).toBeInTheDocument();
    expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
      "data-state",
      "open",
    );
  });

  it("auto-closes once on entering compact and never auto-reopens", async () => {
    const user = userEvent.setup();
    renderShell();
    emitWorkspaceWidth(1000);
    await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));

    emitWorkspaceWidth(919);
    expect(screen.getByRole("button", { name: "展开任务状态栏" })).toBeInTheDocument();
    expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
      "data-state",
      "closed",
    );

    emitWorkspaceWidth(1000);
    expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
      "data-state",
      "closed",
    );
  });

  it("allows a compact user override and closes when the left panel crosses the boundary", async () => {
    const user = userEvent.setup();
    renderShell();
    emitWorkspaceWidth(919);
    await user.click(screen.getByRole("button", { name: "展开任务状态栏" }));
    emitWorkspaceWidth(918);
    expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
      "data-state",
      "open",
    );

    await user.click(screen.getByRole("button", { name: "折叠侧栏" }));
    emitWorkspaceWidth(1000);
    await user.click(screen.getByRole("button", { name: "展开侧栏" }));
    emitWorkspaceWidth(919);
    expect(document.querySelector('[data-slot="run-status-panel-shell"]')).toHaveAttribute(
      "data-state",
      "closed",
    );
  });
});
