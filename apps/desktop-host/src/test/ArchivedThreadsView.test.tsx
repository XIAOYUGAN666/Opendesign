import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const unarchive = vi.fn(async () => undefined);
const requestDelete = vi.fn();
const loadMore = vi.fn(async () => undefined);

const state = {
  threads: {
    archivedThreadIds: ["archived-1"],
    hasMore: false,
    isLoading: false,
    isLoadingMore: false,
    threadIds: [],
    threadItems: [
      {
        id: "archived-1",
        lastMessageAt: new Date("2026-07-13T12:36:00.000Z"),
        title: "归档的结构知识图谱",
      },
    ],
  },
  threadListItem: {
    id: "archived-1",
    lastMessageAt: new Date("2026-07-13T12:36:00.000Z"),
    title: "归档的结构知识图谱",
  },
};

vi.mock("@assistant-ui/react", () => ({
  AuiIf: ({
    children,
    condition,
  }: {
    children: React.ReactNode;
    condition: (value: typeof state) => boolean;
  }) => (condition(state) ? <>{children}</> : null),
  ThreadListItemPrimitive: {
    Root: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  },
  ThreadListPrimitive: {
    Items: ({ children }: { children: () => React.ReactNode }) => <>{children()}</>,
    LoadMore: ({ children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) => (
      <button type="button" onClick={() => void loadMore()} {...props}>
        {children}
      </button>
    ),
    Root: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  },
  useAuiState: (selector: (value: typeof state) => unknown) => selector(state),
}));

vi.mock("@/components/assistant-ui/use-thread-actions", () => ({
  useThreadActions: () => ({
    dialogs: null,
    requestDelete,
    unarchive,
  }),
}));

import { ArchivedThreadsView } from "@/settings/ArchivedThreadsView";
import { formatArchivedThreadDate } from "@/settings/archivedThreadDate";

describe("ArchivedThreadsView", () => {
  beforeEach(() => {
    unarchive.mockClear();
    requestDelete.mockClear();
    loadMore.mockClear();
    state.threads.hasMore = false;
  });

  it("shows title, local time, delete, and unarchive controls", async () => {
    const user = userEvent.setup();
    render(<ArchivedThreadsView />);

    expect(screen.getByRole("heading", { name: "已归档任务" })).toBeInTheDocument();
    expect(screen.getByText("归档的结构知识图谱")).toBeInTheDocument();
    expect(screen.getByText("2026年7月13日 20:36")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "取消归档" }));
    expect(unarchive).toHaveBeenCalledWith("archived-1");

    await user.click(screen.getByRole("button", { name: "删除归档的结构知识图谱" }));
    expect(requestDelete).toHaveBeenCalledWith({
      id: "archived-1",
      title: "归档的结构知识图谱",
    });
  });

  it("uses the local archive date format", () => {
    expect(formatArchivedThreadDate(new Date("2026-07-13T12:36:00.000Z"))).toBe(
      "2026年7月13日 20:36",
    );
  });

  it("uses the official archived LoadMore primitive when the catalog has a cursor", async () => {
    const user = userEvent.setup();
    state.threads.hasMore = true;
    render(<ArchivedThreadsView />);

    await user.click(screen.getByRole("button", { name: "加载更多" }));
    expect(loadMore).toHaveBeenCalledOnce();
  });
});
