import React from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";

import { SidebarProvider } from "@/components/ui/sidebar";
import {
  WorkspaceThreadTree as Tree,
  type WorkspaceThreadTreeProps,
} from "@/features/workspaces/components/workspace-thread-tree";
import { useWorkspaceSidebarPreferences } from "@/features/workspaces/workspace-sidebar-preferences";
import {
  workspaceThreadProjection,
  type WorkspaceThreadItem,
} from "@/features/workspaces/workspace-thread-projection";

let mockThreadItems: readonly WorkspaceThreadItem[] = [];
function mockItems(archived: boolean) {
  return mockThreadItems.filter(
    (item) => (item.status === "archived") === archived,
  );
}
const mockThreadContext = React.createContext<WorkspaceThreadItem | undefined>(
  undefined,
);

function mockPrimitive(tag: "div" | "button") {
  return function Primitive({
    children,
    ...props
  }: React.PropsWithChildren<Record<string, unknown>>) {
    return React.createElement(tag, props, children);
  };
}

const mockItemRename = jest.fn().mockResolvedValue(undefined);
const mockItemDelete = jest.fn().mockResolvedValue(undefined);
const mockUseThreadLoading = jest.fn();
jest.mock("@/features/chat/components/thread-loading-context", () => ({
  useThreadLoading: () => mockUseThreadLoading(),
}));
const mockThreadsItem = jest.fn(() => ({
  rename: mockItemRename,
  delete: mockItemDelete,
}));

jest.mock("@assistant-ui/react", () => {
  const Primitive = mockPrimitive("div");
  const Button = mockPrimitive("button");
  function MockThreadItem({
    item,
    children,
  }: React.PropsWithChildren<{ item: WorkspaceThreadItem }>) {
    return (
      <mockThreadContext.Provider value={item}>
        {children}
      </mockThreadContext.Provider>
    );
  }
  return {
    ThreadListItemPrimitive: {
      Root: Primitive,
      Trigger: Button,
      Title: ({ fallback }: { fallback?: React.ReactNode }) => (
        <>{React.useContext(mockThreadContext)?.title ?? fallback}</>
      ),
    },
    ThreadListPrimitive: {
      ItemByIndex: ({
        index,
        archived,
        components: { ThreadListItem },
      }: {
        index: number;
        archived: boolean;
        components: { ThreadListItem: React.ComponentType };
      }) => (
        <MockThreadItem item={mockItems(archived)[index]!}>
          <ThreadListItem />
        </MockThreadItem>
      ),
      Root: Primitive,
    },
    useAuiState: (selector: (state: unknown) => unknown) =>
      selector({
        threadListItem: React.useContext(mockThreadContext),
        threads: {
          threadIds: mockItems(false).map((item) => item.id),
          archivedThreadIds: mockItems(true).map((item) => item.id),
        },
      }),
    useAui: () => ({
      threads: {
        item: mockThreadsItem,
      },
    }),
  };
});

jest.mock("@/components/ui/dropdown-menu", () => {
  const MenuContext = React.createContext<{
    open: boolean;
    setOpen: (fn: (v: boolean) => boolean) => void;
  } | null>(null);

  return {
    DropdownMenu: ({ children }: React.PropsWithChildren) => {
      const [open, setOpen] = React.useState(false);
      return (
        <MenuContext.Provider value={{ open, setOpen }}>
          {children}
        </MenuContext.Provider>
      );
    },
    DropdownMenuTrigger: ({ render }: { render: React.ReactElement }) => {
      const menu = React.useContext(MenuContext);
      const trigger = render as React.ReactElement<
        React.HTMLAttributes<HTMLElement>
      >;
      return React.cloneElement(trigger, {
        onClick: (event: React.MouseEvent<HTMLElement>) => {
          trigger.props.onClick?.(event);
          menu?.setOpen((cur: boolean) => !cur);
        },
        "aria-expanded": menu?.open,
      });
    },
    DropdownMenuContent: ({ children }: React.PropsWithChildren) => {
      const menu = React.useContext(MenuContext);
      return menu?.open ? <div role="menu">{children}</div> : null;
    },
    DropdownMenuItem: ({
      children,
      onClick,
      ...props
    }: React.PropsWithChildren<{ onClick?: () => void }>) => (
      <button type="button" role="menuitem" onClick={onClick} {...props}>
        {children}
      </button>
    ),
    DropdownMenuSeparator: () => <hr />,
    DropdownMenuSub: ({ children }: React.PropsWithChildren) => <>{children}</>,
    DropdownMenuSubTrigger: ({ children }: React.PropsWithChildren) => (
      <div role="menuitem">{children}</div>
    ),
    DropdownMenuSubContent: () => null,
  };
});

jest.mock("@/hooks/use-mobile", () => ({
  useIsMobile: () => false,
}));

function makeWorkspace() {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    isListed: true,
    systemKey: null,
    name: "结构项目",
    kind: "managed" as const,
    status: "active" as const,
    sortOrder: 0,
    primaryWorkspace: {
      id: "22222222-2222-4222-8222-222222222222",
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
}

function makeThread(id: string, title: string): WorkspaceThreadItem {
  return {
    id,
    remoteId: id,
    title,
    status: "regular",
    custom: { workspaceId: "11111111-1111-4111-8111-111111111111" },
  };
}

function WorkspaceThreadTree(
  props: Omit<
    WorkspaceThreadTreeProps,
    "history" | "onNewWorkspaceChat" | "onSelectThread"
  > &
    Pick<Partial<WorkspaceThreadTreeProps>, "onSelectThread">,
) {
  const history = useWorkspaceSidebarPreferences();
  return (
    <Tree
      history={history}
      onNewWorkspaceChat={jest.fn()}
      onSelectThread={jest.fn()}
      {...props}
    />
  );
}

describe("WorkspaceThreadTree", () => {
  beforeEach(() => {
    mockUseThreadLoading.mockReturnValue(null);
    mockThreadItems = [];
    mockItemRename.mockClear();
    mockItemDelete.mockClear();
    mockThreadsItem.mockClear();
    window.localStorage.clear();
  });

  test("renders matching rows through the official indexed item without an unused more action", () => {
    mockThreadItems = [
      makeThread("thread-1", "审查一"),
      makeThread("thread-2", "审查二"),
      makeThread("thread-3", "审查三"),
    ];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });
    const onToggleWorkspace = jest.fn();
    const onExpandMoreWorkspace = jest.fn();

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={onToggleWorkspace}
          onExpandMoreWorkspace={onExpandMoreWorkspace}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("结构项目")).toBeInTheDocument();
    expect(screen.getByText("审查一")).toBeInTheDocument();
    expect(screen.getByText("审查二")).toBeInTheDocument();
    expect(screen.getByText("审查三")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "结构项目" }));
    expect(onToggleWorkspace).toHaveBeenCalledWith(
      expect.objectContaining({
        key: "workspace:11111111-1111-4111-8111-111111111111",
      }),
    );

    // 外层不应该有单独的“加载更多”按钮
    expect(
      screen.queryByRole("button", { name: "加载更多" }),
    ).not.toBeInTheDocument();

    expect(
      screen.queryByRole("button", { name: "展开显示" }),
    ).not.toBeInTheDocument();
  });

  test("hides a closed workspace's chats until that workspace is opened", () => {
    mockThreadItems = [makeThread("thread-1", "审查一")];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
    });
    const onToggleWorkspace = jest.fn();

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={onToggleWorkspace}
          onExpandMoreWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    const trigger = screen.getByRole("button", { name: "结构项目" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("审查一")).not.toBeInTheDocument();
    fireEvent.click(trigger);
    expect(onToggleWorkspace).toHaveBeenCalledWith(
      expect.objectContaining({ key: `workspace:${workspace.id}` }),
    );
  });

  test("offers a separate expand-display action after an open workspace exceeds initial 20 rows", () => {
    const workspace = makeWorkspace();
    mockThreadItems = Array.from({ length: 25 }, (_, index) =>
      makeThread(`thread-${index}`, `审查${index}`),
    );
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });
    const onExpandMoreWorkspace = jest.fn();

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
          onExpandMoreWorkspace={onExpandMoreWorkspace}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("审查19")).toBeInTheDocument();
    expect(screen.queryByText("审查20")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "展开显示" }));
    expect(onExpandMoreWorkspace).toHaveBeenCalledWith(
      expect.objectContaining({ key: `workspace:${workspace.id}` }),
    );
  });

  test("exposes archived rows separately", () => {
    const workspace = makeWorkspace();
    const archived: WorkspaceThreadItem = {
      ...makeThread("archived", "已归档对话"),
      status: "archived",
    };
    mockThreadItems = [archived];
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    expect(screen.getByRole("region", { name: "已归档" })).toBeInTheDocument();
  });

  test("renders 16px placeholder when thread is idle without MessageSquare icon", () => {
    const thread = makeThread("thread-idle", "空闲线程");
    mockThreadItems = [thread];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    const { container } = render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("空闲线程")).toBeInTheDocument();
    // MessageSquare icon should not exist anywhere
    expect(
      container.querySelector("svg.lucide-message-square"),
    ).not.toBeInTheDocument();
    // Loader should not exist when idle
    expect(
      screen.queryByRole("status", { name: "正在生成" }),
    ).not.toBeInTheDocument();
    // 16px placeholder slot exists
    const placeholder = container.querySelector(
      ".size-4.shrink-0.place-items-center",
    );
    expect(placeholder).toBeInTheDocument();
  });

  test("renders 3x3 matrix loader when thread is running", () => {
    const runningThread: WorkspaceThreadItem = {
      ...makeThread("thread-running", "运行中线程"),
      isRunning: true,
    };
    mockThreadItems = [runningThread];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("运行中线程")).toBeInTheDocument();
    const loader = screen.getByRole("status", { name: "正在生成" });
    expect(loader).toBeInTheDocument();
    expect(loader).toHaveAttribute("data-slot", "thread-item-loader");
    expect(loader).toHaveClass("size-4", "grid-cols-3");
  });

  test("expand-display button includes 16px placeholder and muted style", () => {
    const workspace = makeWorkspace();
    mockThreadItems = Array.from({ length: 25 }, (_, index) =>
      makeThread(`thread-${index}`, `审查${index}`),
    );
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
          onExpandMoreWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    const showAllBtn = screen.getByRole("button", { name: "展开显示" });
    expect(showAllBtn).toHaveClass("text-muted-foreground/75");
    expect(
      showAllBtn.querySelector(".size-4.shrink-0.block"),
    ).toBeInTheDocument();
  });

  test("does not render chevron arrow indicators in workspace folder header", () => {
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: [],
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    const folder = screen.getByRole("region", { name: workspace.name });
    expect(
      folder.querySelector("svg.lucide-chevron-down"),
    ).not.toBeInTheDocument();
    expect(
      folder.querySelector("svg.lucide-chevron-right"),
    ).not.toBeInTheDocument();
  });

  test("allows sidebar actions while a running thread disables rename and deletion", () => {
    const idleThread = makeThread("thread-idle", "空闲线程");
    const runningThread = {
      ...makeThread("thread-running", "运行线程"),
      isRunning: true,
    };
    mockThreadItems = [idleThread, runningThread];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    const actionButtons = screen.getAllByRole("button", { name: "更多操作" });
    expect(actionButtons).toHaveLength(2);
    expect(actionButtons[0]).toBeEnabled();
    fireEvent.click(actionButtons[1]!);
    const menu = within(screen.getByRole("menu"));
    expect(menu.getByRole("menuitem", { name: "置顶" })).toBeEnabled();
    expect(menu.getByRole("menuitem", { name: "重命名" })).toBeDisabled();
    expect(menu.getByRole("menuitem", { name: "永久删除" })).toBeDisabled();
  });

  test("opens rename dialog and renames thread upon form submit", async () => {
    const thread = makeThread("thread-1", "原始标题");
    mockThreadItems = [thread];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    // Click more options
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "更多操作" }));
    });
    // Click rename menu item
    act(() => {
      fireEvent.click(screen.getByRole("menuitem", { name: /重命名/ }));
    });

    // Rename dialog should appear
    expect(
      screen.getByRole("heading", { name: "重命名对话" }),
    ).toBeInTheDocument();
    const input = screen.getByPlaceholderText("对话名称");
    expect(input).toHaveValue("原始标题");

    act(() => {
      fireEvent.change(input, { target: { value: "修改后的标题" } });
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "保存" }));
    });

    expect(mockThreadsItem).toHaveBeenCalledWith({ id: "thread-1" });
    expect(mockItemRename).toHaveBeenCalledWith("修改后的标题");
  });

  test("opens delete alert dialog and deletes thread upon confirmation", async () => {
    const thread = makeThread("thread-1", "待删除标题");
    mockThreadItems = [thread];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    // Click more options
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "更多操作" }));
    });
    // Click delete menu item
    act(() => {
      fireEvent.click(screen.getByRole("menuitem", { name: /删除/ }));
    });

    // AlertDialog should appear
    expect(
      screen.getByRole("heading", { name: "永久删除对话" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("确定要永久删除“待删除标题”吗？删除后将无法恢复。"),
    ).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "确认删除" }));
    });

    expect(mockThreadsItem).toHaveBeenCalledWith({ id: "thread-1" });
    expect(mockItemDelete).toHaveBeenCalledTimes(1);
  });

  test("cancels delete alert dialog without calling delete", async () => {
    const thread = makeThread("thread-1", "待删除标题");
    mockThreadItems = [thread];
    const workspace = makeWorkspace();
    const projection = workspaceThreadProjection({
      workspaces: [workspace],
      threadItems: mockThreadItems,
      expandedWorkspaceIds: new Set([workspace.id]),
    });

    render(
      <SidebarProvider>
        <WorkspaceThreadTree
          projection={projection}
          onToggleWorkspace={jest.fn()}
        />
      </SidebarProvider>,
    );

    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "更多操作" }));
    });
    act(() => {
      fireEvent.click(screen.getByRole("menuitem", { name: /删除/ }));
    });

    expect(
      screen.getByRole("heading", { name: "永久删除对话" }),
    ).toBeInTheDocument();
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "取消" }));
    });

    expect(mockItemDelete).not.toHaveBeenCalled();
  });

  test.each([false, true])(
    "selects the Workspace and delegates thread loading when present (%s)",
    (withLoading) => {
      const selectThread = jest.fn().mockResolvedValue(undefined);
      if (withLoading) mockUseThreadLoading.mockReturnValue({ selectThread });
      const thread = makeThread("thread-1", "审查一");
      mockThreadItems = [thread];
      const workspace = makeWorkspace();
      const projection = workspaceThreadProjection({
        workspaces: [workspace],
        threadItems: mockThreadItems,
        expandedWorkspaceIds: new Set([workspace.id]),
      });
      const onSelectThread = jest.fn();

      render(
        <SidebarProvider>
          <WorkspaceThreadTree
            projection={projection}
            onToggleWorkspace={jest.fn()}
            onSelectThread={onSelectThread}
          />
        </SidebarProvider>,
      );

      const threadButton = screen.getByRole("button", { name: "审查一" });
      expect(fireEvent.click(threadButton)).toBe(!withLoading);
      expect(onSelectThread).toHaveBeenCalledWith(workspace.id);
      expect(selectThread).toHaveBeenCalledTimes(withLoading ? 1 : 0);
      if (withLoading) expect(selectThread).toHaveBeenCalledWith("thread-1");
    },
  );
});
