import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";

import { SidebarProvider } from "@/components/ui/sidebar";
import { ProjectThreadTree } from "@/components/chat/project-thread-tree";
import {
  projectThreadProjection,
  type ProjectThreadItem,
} from "@/lib/projects/project-thread-projection";

let mockThreadItems: readonly ProjectThreadItem[] = [];
const mockThreadContext = React.createContext<ProjectThreadItem | undefined>(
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
const mockThreadsItem = jest.fn((_options: { id: string }) => ({
  rename: mockItemRename,
  delete: mockItemDelete,
}));

jest.mock("@assistant-ui/react", () => {
  const Primitive = mockPrimitive("div");
  const Button = mockPrimitive("button");
  function MockThreadItem({
    item,
    children,
  }: React.PropsWithChildren<{ item: ProjectThreadItem }>) {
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
      Items: ({
        children,
      }: {
        children?: (item: ProjectThreadItem) => React.ReactNode;
      }) => (
        <>
          {mockThreadItems.map((item) => (
            <MockThreadItem key={item.id} item={item}>
              {children?.(item)}
            </MockThreadItem>
          ))}
        </>
      ),
      Root: Primitive,
    },
    useAuiState: (selector: (state: unknown) => unknown) =>
      selector({ threadListItem: React.useContext(mockThreadContext) }),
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
  };
});

jest.mock("@/hooks/use-mobile", () => ({
  useIsMobile: () => false,
}));

function makeProject() {
  return {
    id: "11111111-1111-4111-8111-111111111111",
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
      syncPolicyVersion: 1,
      lastValidatedAt: null,
    },
    createdAt: null,
    updatedAt: null,
  };
}

function makeThread(id: string, title: string): ProjectThreadItem {
  return {
    id,
    remoteId: id,
    title,
    status: "regular",
    custom: { projectId: "11111111-1111-4111-8111-111111111111" },
  };
}

describe("ProjectThreadTree", () => {
  beforeEach(() => {
    mockThreadItems = [];
    mockItemRename.mockClear();
    mockItemDelete.mockClear();
    mockThreadsItem.mockClear();
  });

  test("renders matching rows through the official Items and expands within project folder without outer button", () => {
    mockThreadItems = [
      makeThread("thread-1", "审查一"),
      makeThread("thread-2", "审查二"),
      makeThread("thread-3", "审查三"),
    ];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });
    const onToggleProject = jest.fn();
    const onExpandMoreProject = jest.fn();

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore
          isLoadingMore={false}
          onToggleProject={onToggleProject}
          onExpandMoreProject={onExpandMoreProject}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("结构项目")).toBeInTheDocument();
    expect(screen.getByText("审查一")).toBeInTheDocument();
    expect(screen.getByText("审查二")).toBeInTheDocument();
    expect(screen.getByText("审查三")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "结构项目" }));
    expect(onToggleProject).toHaveBeenCalledWith(
      expect.objectContaining({
        key: "project:11111111-1111-4111-8111-111111111111",
      }),
    );

    // 外层不应该有单独的“加载更多”按钮
    expect(
      screen.queryByRole("button", { name: "加载更多" }),
    ).not.toBeInTheDocument();

    // 在项目内因为 hasMore 为 true，显示“展开显示”按钮
    const expandButton = screen.getByRole("button", { name: "展开显示" });
    expect(expandButton).toBeInTheDocument();
    fireEvent.click(expandButton);
    expect(onExpandMoreProject).toHaveBeenCalledTimes(1);
  });

  test("hides a closed project's conversations until that project is opened", () => {
    mockThreadItems = [makeThread("thread-1", "审查一")];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
    });
    const onToggleProject = jest.fn();

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={onToggleProject}
          onExpandMoreProject={jest.fn()}
        />
      </SidebarProvider>,
    );

    const trigger = screen.getByRole("button", { name: "结构项目" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("审查一")).not.toBeInTheDocument();
    fireEvent.click(trigger);
    expect(onToggleProject).toHaveBeenCalledWith(
      expect.objectContaining({ key: `project:${project.id}` }),
    );
  });

  test("offers a separate expand-display action after an open project exceeds initial 20 rows", () => {
    const project = makeProject();
    mockThreadItems = Array.from({ length: 25 }, (_, index) =>
      makeThread(`thread-${index}`, `审查${index}`),
    );
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });
    const onExpandMoreProject = jest.fn();

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onExpandMoreProject={onExpandMoreProject}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("审查19")).toBeInTheDocument();
    expect(screen.queryByText("审查20")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "展开显示" }));
    expect(onExpandMoreProject).toHaveBeenCalledWith(
      expect.objectContaining({ key: `project:${project.id}` }),
    );
  });

  test("exposes archived rows separately", () => {
    const project = makeProject();
    const archived: ProjectThreadItem = {
      ...makeThread("archived", "已归档对话"),
      status: "archived",
    };
    mockThreadItems = [archived];
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onShowAllProject={jest.fn()}
          onLoadMore={jest.fn()}
        />
      </SidebarProvider>,
    );

    expect(screen.getByRole("region", { name: "已归档" })).toBeInTheDocument();
  });

  test("renders 16px placeholder when thread is idle without MessageSquare icon", () => {
    const thread = makeThread("thread-idle", "空闲线程");
    mockThreadItems = [thread];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    const { container } = render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onShowAllProject={jest.fn()}
          onLoadMore={jest.fn()}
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
    const placeholder = container.querySelector(".size-4.shrink-0.block");
    expect(placeholder).toBeInTheDocument();
  });

  test("renders 3x3 matrix loader when thread is running", () => {
    const runningThread: ProjectThreadItem = {
      ...makeThread("thread-running", "运行中线程"),
      isRunning: true,
    };
    mockThreadItems = [runningThread];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onShowAllProject={jest.fn()}
          onLoadMore={jest.fn()}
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
    const project = makeProject();
    mockThreadItems = Array.from({ length: 25 }, (_, index) =>
      makeThread(`thread-${index}`, `审查${index}`),
    );
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onExpandMoreProject={jest.fn()}
        />
      </SidebarProvider>,
    );

    const showAllBtn = screen.getByRole("button", { name: "展开显示" });
    expect(showAllBtn).toHaveClass("text-muted-foreground/75");
    expect(
      showAllBtn.querySelector(".size-4.shrink-0.block"),
    ).toBeInTheDocument();
  });

  test("does not render chevron arrow indicators in project folder header", () => {
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: [],
      expandedProjectIds: new Set([project.id]),
    });

    const { container } = render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
        />
      </SidebarProvider>,
    );

    // ChevronDown / ChevronRight should not exist in the folder header
    expect(
      container.querySelector("svg.lucide-chevron-down"),
    ).not.toBeInTheDocument();
    expect(
      container.querySelector("svg.lucide-chevron-right"),
    ).not.toBeInTheDocument();
  });

  test("renders more options button for threads and disables it when thread is running", () => {
    const idleThread = makeThread("thread-idle", "空闲线程");
    const runningThread = {
      ...makeThread("thread-running", "运行线程"),
      isRunning: true,
    };
    mockThreadItems = [idleThread, runningThread];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
        />
      </SidebarProvider>,
    );

    const actionButtons = screen.getAllByRole("button", { name: "更多操作" });
    expect(actionButtons).toHaveLength(2);
    expect(actionButtons[0]).toBeEnabled();
    expect(actionButtons[1]).toBeDisabled();
  });

  test("opens rename dialog and renames thread upon form submit", async () => {
    const thread = makeThread("thread-1", "原始标题");
    mockThreadItems = [thread];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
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
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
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
      screen.getByRole("heading", { name: "删除对话" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("确定要删除该对话吗？删除后将无法恢复。"),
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
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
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
      screen.getByRole("heading", { name: "删除对话" }),
    ).toBeInTheDocument();
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "取消" }));
    });

    expect(mockItemDelete).not.toHaveBeenCalled();
  });

  test("invokes onSelectThread when clicking a thread item", () => {
    const thread = makeThread("thread-1", "审查一");
    mockThreadItems = [thread];
    const project = makeProject();
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });
    const onSelectThread = jest.fn();

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onSelectThread={onSelectThread}
        />
      </SidebarProvider>,
    );

    const threadButton = screen.getByRole("button", { name: "审查一" });
    fireEvent.click(threadButton);
    expect(onSelectThread).toHaveBeenCalledWith(
      "thread-1",
      expect.objectContaining({ key: `project:${project.id}` }),
    );
  });
});
