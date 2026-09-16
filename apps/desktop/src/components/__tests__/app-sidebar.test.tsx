import { fireEvent, render, screen } from "@testing-library/react";

import { AppSidebar } from "@/components/app-sidebar";
import { SidebarProvider } from "@/components/ui/sidebar";

const mockUseAgentServerRuntime = jest.fn();
const mockUseProjectRuntime = jest.fn();
const mockUseProjectSelection = jest.fn();
const mockUseThreadListStatus = jest.fn();
const mockUsePathname = jest.fn(() => "/");
const mockPush = jest.fn();

jest.mock("next/navigation", () => ({
  usePathname: () => mockUsePathname(),
  useRouter: () => ({ push: mockPush }),
}));

jest.mock("@/components/MyAssistant", () => ({
  useAgentServerRuntime: () => mockUseAgentServerRuntime(),
  useProjectRuntime: () => mockUseProjectRuntime(),
  useThreadListStatus: () => mockUseThreadListStatus(),
}));

jest.mock("@/hooks/use-project-selection", () => ({
  useProjectSelection: () => mockUseProjectSelection(),
}));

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
      Items: ({
        children,
      }: {
        children?: (value: unknown) => React.ReactNode;
      }) => (children ? <>{children({})}</> : null),
      LoadMore: Button,
    },
    ThreadListItemPrimitive: {
      Root: ThreadItemRoot,
      Trigger: Button,
      Title: ({ fallback }: { fallback?: React.ReactNode }) => <>{fallback}</>,
    },
    useAuiState: (selector: (state: unknown) => unknown) =>
      selector({
        threadListItem: undefined,
        threads: {
          threadItems: [],
          mainThreadId: undefined,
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

  beforeEach(() => {
    window.localStorage.clear();
    mockUseAgentServerRuntime.mockReset();
    mockUseProjectRuntime.mockReset();
    mockUseProjectSelection.mockReset();
    mockUseThreadListStatus.mockReset();
    mockUsePathname.mockReturnValue("/");
    mockPush.mockReset();
    retry.mockReset();
    reload.mockClear();
    mockUseProjectRuntime.mockReturnValue({
      catalog: {
        activeProjects: [],
      },
    });
    mockUseProjectSelection.mockReturnValue({
      reset: jest.fn(),
      store: { get: jest.fn(() => null) },
    });
  });

  function renderSidebar(
    phase: "failed" | "ready" = "failed",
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
          : {
              phase: "failed",
              error: { category: "serverExited", retryable: true },
            },
      retry,
    });
    mockUseThreadListStatus.mockReturnValue({
      status: listStatus,
      isLoading: listStatus === "loading",
      isLoadingMore: false,
      hasMore,
      reload,
      loadMore: jest.fn(async () => undefined),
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

  it("keeps new conversation in place but disables it while Agent Server has failed", () => {
    renderSidebar();

    expect(screen.getByRole("button", { name: "新对话" })).toBeDisabled();
    expect(screen.getByText("暂时不可用")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "插件" })).toHaveAttribute(
      "href",
      "/plugins",
    );
  });

  it("places knowledge immediately below new conversation and marks the route active", () => {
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

  it("renders an enabled new conversation action and loading skeleton when ready", () => {
    renderSidebar("ready", "loading");

    expect(screen.getByRole("button", { name: "新对话" })).toBeEnabled();
    expect(
      document.querySelectorAll('[data-slot="sidebar-menu-skeleton"]').length,
    ).toBeGreaterThan(0);
  });

  it("opens the conversation route after starting a new thread from knowledge", () => {
    const reset = jest.fn();
    mockUsePathname.mockReturnValue("/knowledge");
    mockUseProjectSelection.mockReturnValue({
      reset,
      store: { get: jest.fn(() => null) },
    });
    renderSidebar("ready");

    fireEvent.click(screen.getByRole("button", { name: "新对话" }));

    expect(reset).toHaveBeenCalledTimes(1);
    expect(mockPush).toHaveBeenCalledWith("/");
  });

  it("uses a static projects label instead of a global history toggle", () => {
    renderSidebar("ready");

    expect(
      screen.getByText("项目", {
        selector: '[data-slot="sidebar-group-label"]',
      }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "历史记录" }),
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

  it("shows load more when the adapter reports another page", () => {
    renderSidebar("ready", "ready", true);

    expect(
      screen.getByRole("button", { name: "加载更多" }),
    ).toBeInTheDocument();
  });
});
