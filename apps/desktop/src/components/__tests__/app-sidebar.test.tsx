import { fireEvent, render, screen, within } from "@testing-library/react";

import { AppSidebar } from "@/components/app-sidebar";
import { SidebarProvider } from "@/components/ui/sidebar";

const mockUseAgentServerRuntime = jest.fn();
const mockUseWorkspaceRuntime = jest.fn();
const mockUseWorkspaceSelection = jest.fn();
const mockUseThreadListStatus = jest.fn();
const mockUsePathname = jest.fn(() => "/");
const mockPush = jest.fn();
const mockUseThreadLoading = jest.fn();
jest.mock("@/features/chat/components/thread-loading-context", () => ({
  useThreadLoading: () => mockUseThreadLoading(),
}));

jest.mock("next/navigation", () => ({
  usePathname: () => mockUsePathname(),
  useRouter: () => ({ push: mockPush }),
}));

jest.mock("@/features/chat/MyAssistant", () => ({
  useThreadListStatus: () => mockUseThreadListStatus(),
}));
jest.mock("@/lib/backend/lifecycle/agent-runtime", () => ({
  useAgentServerRuntime: () => mockUseAgentServerRuntime(),
}));
jest.mock("@/features/workspaces/runtime", () => ({
  useWorkspaceRuntime: () => mockUseWorkspaceRuntime(),
}));

jest.mock("@/features/workspaces/hooks/use-workspace-selection", () => ({
  useWorkspaceSelection: () => mockUseWorkspaceSelection(),
}));

import React, { createContext, useContext } from "react";

let mockThreadsState = {
  threadItems: [] as Array<Record<string, unknown>>,
  mainThreadId: undefined as string | undefined,
  newThreadId: undefined as string | undefined,
};

const mockThreadContext = createContext<
  { id?: string; title?: string } | undefined
>(undefined);

jest.mock("@assistant-ui/react", () => {
  const Button = ({ children, ...props }: React.ComponentProps<"button">) => (
    <button {...props}>{children}</button>
  );
  const Root = ({ children }: React.PropsWithChildren) => <>{children}</>;
  const ThreadItemRoot = ({
    children,
    ...props
  }: React.PropsWithChildren<React.ComponentProps<"div">>) => (
    <div data-active="true" {...props}>
      {children}
    </div>
  );

  return {
    ThreadListPrimitive: {
      Root,
      New: Button,
      ItemByIndex: ({
        index,
        archived,
        components: { ThreadListItem },
      }: {
        index: number;
        archived: boolean;
        components: { ThreadListItem: React.ComponentType };
      }) => {
        const item = mockThreadsState.threadItems.filter(
          (item) => (item.status === "archived") === archived,
        )[index];
        return (
          <mockThreadContext.Provider value={item}>
            <ThreadListItem />
          </mockThreadContext.Provider>
        );
      },
      LoadMore: Button,
    },
    ThreadListItemPrimitive: {
      Root: ThreadItemRoot,
      Trigger: Button,
      Title: ({ fallback }: { fallback?: React.ReactNode }) => {
        const item = useContext(mockThreadContext);
        return <>{item?.title ?? fallback}</>;
      },
    },
    useAuiState: (selector: (state: unknown) => unknown) => {
      const item = useContext(mockThreadContext);
      return selector({
        threadListItem: item,
        threads: {
          ...mockThreadsState,
          threadIds: mockThreadsState.threadItems
            .filter((thread) => thread.status !== "archived")
            .map((thread) => thread.id),
          archivedThreadIds: mockThreadsState.threadItems
            .filter((thread) => thread.status === "archived")
            .map((thread) => thread.id),
        },
      });
    },
    useAui: () => ({
      threads: {
        item: () => ({
          rename: jest.fn(),
          delete: jest.fn(),
        }),
      },
    }),
  };
});

jest.mock("@/hooks/use-mobile", () => ({
  useIsMobile: () => false,
}));

describe("AppSidebar", () => {
  const retry = jest.fn();
  const reload = jest.fn(async () => undefined);
  const loadMore = jest.fn(async () => undefined);

  beforeEach(() => {
    mockUseThreadLoading.mockReturnValue(null);
    window.localStorage.clear();
    mockUseAgentServerRuntime.mockReset();
    mockUseWorkspaceRuntime.mockReset();
    mockUseWorkspaceSelection.mockReset();
    mockUseThreadListStatus.mockReset();
    mockUsePathname.mockReturnValue("/");
    mockPush.mockReset();
    retry.mockReset();
    reload.mockClear();
    loadMore.mockClear();
    mockUseWorkspaceRuntime.mockReturnValue({
      catalog: {
        activeWorkspaces: [],
      },
    });
    mockUseWorkspaceSelection.mockReturnValue({
      reset: jest.fn(),
      store: { get: jest.fn(() => null) },
    });
    mockThreadsState = {
      threadItems: [],
      mainThreadId: undefined,
      newThreadId: undefined,
    };
  });

  function renderSidebar(
    phase: "failed" | "ready" | "booting" = "failed",
    listStatus: "ready" | "loading" | "error" = "ready",
    hasMore = false,
  ) {
    mockUseAgentServerRuntime.mockReturnValue({
      state:
        phase === "ready"
          ? {
              phase: "ready",
              connection: {
                agentServerUrl: "http://127.0.0.1:8123",
                assistantId: "agent",
                uiAccessToken: "agent-ui-access-token",
              },
            }
          : phase === "failed"
            ? {
                phase: "failed",
                error: { category: "serverExited", retryable: true },
              }
            : { phase },
      retry,
    });
    mockUseThreadListStatus.mockReturnValue({
      status: listStatus,
      isLoading: listStatus === "loading",
      isLoadingMore: false,
      hasMore,
      reload,
      loadMore,
    });

    return render(
      <SidebarProvider>
        <AppSidebar />
      </SidebarProvider>,
    );
  }

  it("keeps the sidebar below the title bar and inherits the official icon widths", () => {
    renderSidebar();

    screen.getByRole("navigation", { name: "主导航" });
    const container = screen.getByTestId("app-sidebar");
    const wrapper = document.querySelector('[data-slot="sidebar-wrapper"]');
    const header = document.querySelector('[data-slot="sidebar-header"]');

    expect(container).toHaveStyle({
      top: "2.5rem",
      bottom: "0px",
      height: "auto",
    });
    expect(wrapper).toHaveStyle({
      "--sidebar-width": "16rem",
      "--sidebar-width-icon": "3rem",
    });
    expect(header).toHaveClass("h-12");
  });

  it.each(["booting", "failed"] as const)(
    "keeps new chat selected and navigable from / while %s",
    (phase) => {
      renderSidebar(phase);

      expect(screen.getByRole("link", { name: "新对话" })).toHaveAttribute(
        "aria-current",
        "page",
      );
    },
  );

  it.each(["/knowledge", "/plugins"])(
    "links back to recovery from %s",
    (path) => {
      mockUsePathname.mockReturnValue(path);
      renderSidebar();

      const newChat = screen.getByRole("link", { name: "新对话" });
      expect(newChat).toHaveAttribute("href", "/");
      expect(newChat).not.toHaveAttribute("aria-current");
      expect(screen.getByText("暂时不可用")).toBeInTheDocument();
    },
  );

  it("places knowledge immediately below new chat and marks the route active", () => {
    mockUsePathname.mockReturnValue("/knowledge");
    renderSidebar();

    const items = Array.from(
      document.querySelectorAll('[data-slot="sidebar-menu-item"]'),
    );
    expect(items[0]).toHaveTextContent("新对话");
    expect(items[1]).toHaveTextContent("知识库");
    expect(items[2]).toHaveTextContent("插件");
    expect(screen.getByRole("link", { name: "知识库" })).toHaveAttribute(
      "href",
      "/knowledge",
    );
    expect(screen.getByRole("link", { name: "知识库" })).toHaveAttribute(
      "data-active",
    );
    expect(screen.getByRole("link", { name: "插件" })).toHaveAttribute(
      "href",
      "/plugins",
    );
  });

  it("renders an enabled new chat action and loading skeleton when ready", () => {
    renderSidebar("ready", "loading");

    expect(screen.getByRole("button", { name: "新对话" })).toBeEnabled();
    expect(
      document.querySelectorAll('[data-slot="sidebar-menu-skeleton"]').length,
    ).toBeGreaterThan(0);
  });

  it.each([false, true])(
    "starts a new thread through the optional loading owner from knowledge (%s)",
    (withLoading) => {
      const newThread = jest.fn().mockResolvedValue(undefined);
      if (withLoading) mockUseThreadLoading.mockReturnValue({ newThread });
      const reset = jest.fn();
      mockUsePathname.mockReturnValue("/knowledge");
      mockUseWorkspaceSelection.mockReturnValue({
        reset,
        store: { get: jest.fn(() => null) },
      });
      renderSidebar("ready");

      expect(
        fireEvent.click(screen.getByRole("button", { name: "新对话" })),
      ).toBe(!withLoading);

      expect(reset).toHaveBeenCalledTimes(1);
      expect(mockPush).toHaveBeenCalledWith("/");
      expect(newThread).toHaveBeenCalledTimes(withLoading ? 1 : 0);
    },
  );

  it("collapses the pinned and project sections independently", () => {
    window.localStorage.setItem(
      "sidebar.history.v1",
      JSON.stringify({ pinnedThreads: ["pinned-thread"] }),
    );
    mockThreadsState.threadItems = [
      {
        id: "pinned-thread",
        remoteId: "pinned-thread",
        title: "置顶对话",
        status: "regular",
      },
    ];
    renderSidebar("ready");

    const pinned = screen.getByRole("button", { name: "置顶" });
    const projects = screen.getByRole("button", { name: "项目" });
    expect(pinned).toHaveAttribute("aria-expanded", "true");
    expect(projects).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(pinned);
    expect(pinned).toHaveAttribute("aria-expanded", "false");
    expect(projects).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(projects);
    expect(projects).toHaveAttribute("aria-expanded", "false");
  });

  it("hides the pinned section while it is empty", () => {
    renderSidebar("ready");
    expect(
      screen.queryByRole("button", { name: "置顶" }),
    ).not.toBeInTheDocument();
  });

  it("shows a retry action for list errors", () => {
    renderSidebar("ready", "error");

    expect(screen.getByText("加载失败")).toBeInTheDocument();
    const retryButton = screen.getByRole("button", { name: "重试" });
    expect(retryButton).toBeInTheDocument();
    fireEvent.click(retryButton);
    expect(reload).toHaveBeenCalledTimes(1);

    // The error state intentionally takes precedence over the stale list.
    expect(
      screen.queryByRole("button", { name: "加载更多" }),
    ).not.toBeInTheDocument();
  });

  it("hides the default folder when it contains no chats", () => {
    renderSidebar("ready", "ready", true);

    expect(
      screen.queryByRole("region", { name: "未分组" }),
    ).not.toBeInTheDocument();
    expect(loadMore).toHaveBeenCalledTimes(1);
  });

  it.each([0, 20])(
    "hides pagination in a workspace with %i chats even if more history exists",
    (count) => {
      const workspace = {
        id: "workspace-1",
        isListed: true,
        systemKey: null,
        name: "结构项目",
        kind: "managed" as const,
        status: "active" as const,
        sortOrder: 0,
        primaryWorkspace: {
          id: "ws-1",
          kind: "managed" as const,
          displayName: "结构项目",
          displayPath: "…/结构项目",
          status: "active" as const,
          bindingVersion: 1,
          lastValidatedAt: null,
        },
        createdAt: null,
        updatedAt: null,
      };
      mockUseWorkspaceRuntime.mockReturnValue({
        catalog: { activeWorkspaces: [workspace] },
      });
      mockThreadsState.threadItems = Array.from(
        { length: count },
        (_, index) => ({
          id: `existing-${index}`,
          remoteId: `existing-${index}`,
          status: "regular",
          custom: { workspaceId: workspace.id },
        }),
      );

      renderSidebar("ready", "ready", true);

      expect(
        screen.queryByRole("button", { name: "加载更多" }),
      ).not.toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: "结构项目" }));

      const group = within(screen.getByRole("region", { name: "结构项目" }));
      expect(
        group.queryByRole("button", { name: "展开显示" }),
      ).not.toBeInTheDocument();
    },
  );

  it("resets expanded count back to initial 20 when workspace folder is collapsed and reopened", () => {
    const workspace = {
      id: "workspace-1",
      isListed: true,
      systemKey: null,
      name: "结构项目",
      kind: "managed" as const,
      status: "active" as const,
      sortOrder: 0,
      primaryWorkspace: {
        id: "ws-1",
        kind: "managed" as const,
        displayName: "结构项目",
        displayPath: "…/结构项目",
        status: "active" as const,
        bindingVersion: 1,
        lastValidatedAt: null,
      },
      createdAt: null,
      updatedAt: null,
    };
    mockUseWorkspaceRuntime.mockReturnValue({
      catalog: { activeWorkspaces: [workspace] },
    });

    const threadItems = Array.from({ length: 45 }, (_, index) => ({
      id: `thread-${index}`,
      remoteId: `thread-${index}`,
      title: `审查对话-${index}`,
      status: "regular" as const,
      custom: { workspaceId: workspace.id },
      isRunning: false,
    }));
    mockThreadsState = {
      ...mockThreadsState,
      threadItems,
      mainThreadId: undefined,
    };

    renderSidebar("ready", "ready", false);

    // 展开项目
    const trigger = screen.getByRole("button", { name: "结构项目" });
    fireEvent.click(trigger);

    // 初始展示 20 个（0..19），第 21 个（index 20）不在文档中
    expect(screen.getByText("审查对话-19")).toBeInTheDocument();
    expect(screen.queryByText("审查对话-20")).not.toBeInTheDocument();

    // 点击“展开显示”
    fireEvent.click(screen.getByRole("button", { name: "展开显示" }));

    expect(screen.getByText("审查对话-20")).toBeInTheDocument();
    expect(screen.getByText("审查对话-39")).toBeInTheDocument();
    expect(screen.queryByText("审查对话-40")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "展开显示" }));
    expect(screen.getByText("审查对话-44")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "展开显示" }),
    ).not.toBeInTheDocument();

    // 收起折叠项目
    fireEvent.click(trigger);
    expect(screen.queryByText("审查对话-0")).not.toBeInTheDocument();

    // 再次点击展开项目
    fireEvent.click(trigger);

    // 验证重置：重新展示初始 20 个，第 21 个被重新折叠
    expect(screen.getByText("审查对话-19")).toBeInTheDocument();
    expect(screen.queryByText("审查对话-20")).not.toBeInTheDocument();
  });

  it("navigates to chat and uses the project only when starting a new draft", () => {
    const select = jest.fn(() => true);
    const newThread = jest.fn().mockResolvedValue(undefined);
    mockUseThreadLoading.mockReturnValue({
      newThread,
      selectThread: jest.fn(),
    });
    mockUsePathname.mockReturnValue("/knowledge");
    mockUseWorkspaceSelection.mockReturnValue({
      reset: jest.fn(),
      selection: null,
      store: { get: jest.fn(() => null), select },
    });

    const workspace = {
      id: "workspace-1",
      isListed: true,
      systemKey: null,
      name: "结构项目",
      kind: "managed" as const,
      status: "active" as const,
      sortOrder: 0,
      primaryWorkspace: {
        id: "ws-1",
        kind: "managed" as const,
        displayName: "结构项目",
        displayPath: "…/结构项目",
        status: "active" as const,
        bindingVersion: 1,
        lastValidatedAt: null,
      },
      createdAt: null,
      updatedAt: null,
    };
    mockUseWorkspaceRuntime.mockReturnValue({
      catalog: { activeWorkspaces: [workspace] },
    });

    mockThreadsState = {
      threadItems: [
        {
          id: "thread-1",
          remoteId: "thread-1",
          title: "测试对话",
          status: "regular" as const,
          custom: { workspaceId: workspace.id },
          isRunning: false,
        },
      ],
      mainThreadId: undefined,
      newThreadId: "draft-id",
    };

    renderSidebar("ready");

    // 展开项目
    fireEvent.click(screen.getByRole("button", { name: "结构项目" }));

    // 点击该项目下的对话线程
    fireEvent.click(screen.getByRole("button", { name: "测试对话" }));

    expect(mockPush).toHaveBeenCalledWith("/");
    expect(select).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "在结构项目中新对话" }));
    expect(select).toHaveBeenCalledWith("draft-id", {
      workspaceId: "workspace-1",
      workspaceBindingVersion: 1,
    });
    expect(newThread).toHaveBeenCalledTimes(1);
  });
});
