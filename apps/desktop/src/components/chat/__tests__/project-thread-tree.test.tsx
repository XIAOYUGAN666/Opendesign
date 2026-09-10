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

  test("renders matching rows through the official Items and loads more globally", () => {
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
    const onShowAllProject = jest.fn();
    const onLoadMore = jest.fn();

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore
          isLoadingMore={false}
          onToggleProject={onToggleProject}
          onShowAllProject={onShowAllProject}
          onLoadMore={onLoadMore}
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
    fireEvent.click(screen.getByRole("button", { name: "加载更多" }));
    expect(onLoadMore).toHaveBeenCalledTimes(1);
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
          onShowAllProject={jest.fn()}
          onLoadMore={jest.fn()}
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

  test("offers a separate expand-display action after an open project reaches five rows", () => {
    const project = makeProject();
    mockThreadItems = Array.from({ length: 6 }, (_, index) =>
      makeThread(`thread-${index}`, `审查${index}`),
    );
    const projection = projectThreadProjection({
      projects: [project],
      threadItems: mockThreadItems,
      expandedProjectIds: new Set([project.id]),
    });
    const onShowAllProject = jest.fn();

    render(
      <SidebarProvider>
        <ProjectThreadTree
          projection={projection}
          hasMore={false}
          isLoadingMore={false}
          onToggleProject={jest.fn()}
          onShowAllProject={onShowAllProject}
          onLoadMore={jest.fn()}
        />
      </SidebarProvider>,
    );

    expect(screen.getByText("审查4")).toBeInTheDocument();
    expect(screen.queryByText("审查5")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "展开显示" }));
    expect(onShowAllProject).toHaveBeenCalledWith(
      expect.objectContaining({ key: `project:${project.id}` }),
    );
  });

  test("keeps migration rows read-only and exposes archived rows separately", () => {
    const project = makeProject();
    const legacy: ProjectThreadItem = {
      id: "legacy",
      remoteId: "legacy",
      title: "旧对话",
      status: "regular",
      custom: { migrationState: "pending" },
    };
    const archived: ProjectThreadItem = {
      ...makeThread("archived", "已归档对话"),
      status: "archived",
    };
    mockThreadItems = [legacy, archived];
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

    const migrationRegion = screen.getByRole("region", { name: "正在迁移" });
    expect(migrationRegion.querySelector("button")).toBeEnabled();
    expect(screen.getByRole("region", { name: "已归档" })).toBeInTheDocument();
    expect(screen.getByText("旧对话")).toBeInTheDocument();
  });
});
