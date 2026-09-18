import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";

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
    expect(container.querySelector("svg.lucide-message-square")).not.toBeInTheDocument();
    // Loader should not exist when idle
    expect(screen.queryByRole("status", { name: "正在生成" })).not.toBeInTheDocument();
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
    expect(showAllBtn.querySelector(".size-4.shrink-0.block")).toBeInTheDocument();
  });
});
