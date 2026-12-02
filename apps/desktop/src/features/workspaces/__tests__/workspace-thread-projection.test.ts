import {
  workspaceThreadProjection,
  type WorkspaceThreadItem,
} from "@/features/workspaces/workspace-thread-projection";

function makeWorkspace(id: string, name: string) {
  return {
    id,
    isListed: true,
    systemKey: null,
    name,
    kind: "managed" as const,
    status: "active" as const,
    sortOrder: 0,
    primaryWorkspace: {
      id: "33333333-3333-4333-8333-333333333333",
      kind: "managed" as const,
      displayName: name,
      displayPath: `…/${name}`,
      status: "active" as const,
      bindingVersion: 1,
      lastValidatedAt: null,
    },
    createdAt: null,
    updatedAt: null,
  };
}

function makeThread(
  id: string,
  custom: Record<string, unknown> | undefined,
  status: WorkspaceThreadItem["status"] = "regular",
): WorkspaceThreadItem {
  return {
    id,
    remoteId: id,
    status,
    custom,
    isRunning: false,
  };
}

const firstWorkspace = makeWorkspace(
  "11111111-1111-4111-8111-111111111111",
  "项目一",
);
const secondWorkspace = makeWorkspace(
  "22222222-2222-4222-8222-222222222222",
  "项目二",
);

describe("workspaceThreadProjection", () => {
  test("only includes the default folder for visible ungrouped chats", () => {
    const empty = workspaceThreadProjection({
      workspaces: [],
      threadItems: [
        makeThread("archived", undefined, "archived"),
        makeThread("deleted", undefined, "deleted"),
        { ...makeThread("draft", undefined, "new"), remoteId: undefined },
      ],
      activeThreadId: "draft",
    });
    expect(empty.activeGroups).toEqual([]);
    expect(empty.activeThreadGroupKey).toBeNull();

    const oldThread = makeThread("old-thread", undefined);
    const collapsed = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: [oldThread],
      expandedWorkspaceIds: new Set(),
    });
    const defaultFolder = collapsed.activeGroups.find(
      ({ key }) => key === "ungrouped",
    );
    expect(defaultFolder).toMatchObject({
      expanded: false,
      workspace: null,
      threads: [oldThread],
      visibleThreads: [],
    });
  });

  test("keeps newly initialized runtime items visible before server creation metadata arrives", () => {
    const recent = makeThread("new-runtime-item", {
      workspaceId: firstWorkspace.id,
    });
    const history = Array.from({ length: 21 }, (_, index) =>
      makeThread(`saved-${index}`, {
        workspaceId: firstWorkspace.id,
        createdAt: "2026-01-01T10:00:00Z",
      }),
    );
    const result = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: [recent, ...history],
      expandedWorkspaceIds: new Set([firstWorkspace.id]),
    });
    expect(result.activeGroups[0]?.visibleThreads[0]?.id).toBe(
      "new-runtime-item",
    );
    expect(result.activeGroups[0]?.visibleThreads).toHaveLength(20);
  });

  test("keeps workspaces closed independently, then previews twenty rows before step expansion", () => {
    const threads = Array.from({ length: 25 }, (_, index) =>
      makeThread(`thread-${index}`, { workspaceId: firstWorkspace.id }),
    );
    const closed = workspaceThreadProjection({
      workspaces: [firstWorkspace, secondWorkspace],
      threadItems: threads,
      activeThreadId: "thread-0",
    });

    expect(closed.activeGroups.map((group) => group.label)).toEqual([
      "项目一",
      "项目二",
    ]);
    expect(closed.activeGroups[0]).toMatchObject({
      expanded: false,
      visibleThreads: [],
    });
    expect(closed.activeThreadGroupKey).toBe(`workspace:${firstWorkspace.id}`);

    const preview = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: threads,
      expandedWorkspaceIds: new Set([firstWorkspace.id]),
    }).activeGroups[0];
    expect(preview?.visibleThreads).toHaveLength(20);
    expect(preview?.hiddenLoadedCount).toBe(5);

    const stepExpanded = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: threads,
      expandedWorkspaceIds: new Set([firstWorkspace.id]),
      workspaceVisibleLimits: new Map([[firstWorkspace.id, 30]]),
    }).activeGroups[0];
    expect(stepExpanded?.visibleThreads).toHaveLength(25);
    expect(stepExpanded?.hiddenLoadedCount).toBe(0);

    const fullyExpanded = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: threads,
      expandedWorkspaceIds: new Set([firstWorkspace.id]),
      fullyExpandedWorkspaceIds: new Set([firstWorkspace.id]),
    }).activeGroups[0];
    expect(fullyExpanded?.visibleThreads).toHaveLength(25);
    expect(fullyExpanded?.hiddenLoadedCount).toBe(0);
  });

  test("filters out unsent draft threads, but displays running or initialized threads", () => {
    const unsentDraft: WorkspaceThreadItem = {
      id: "draft-1",
      remoteId: undefined,
      status: "new",
      custom: { workspaceId: firstWorkspace.id },
      isRunning: false,
    };
    const sendingThread: WorkspaceThreadItem = {
      id: "sending-1",
      remoteId: undefined,
      status: "new",
      custom: { workspaceId: firstWorkspace.id },
      isRunning: true,
    };
    const initializedThread: WorkspaceThreadItem = {
      id: "regular-1",
      remoteId: "remote-1",
      status: "regular",
      custom: { workspaceId: firstWorkspace.id },
      isRunning: false,
    };

    const projection = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: [unsentDraft, sendingThread, initializedThread],
      expandedWorkspaceIds: new Set([firstWorkspace.id]),
    });

    const group = projection.activeGroups[0];
    expect(group?.threads.map((t) => t.id)).toEqual(["sending-1", "regular-1"]);
    expect(group?.visibleThreads.some((t) => t.id === "draft-1")).toBe(false);
  });

  test("stably sorts threads by createdAt descending, ignoring subsequent lastMessageAt changes", () => {
    const olderThread: WorkspaceThreadItem = {
      id: "older",
      remoteId: "older",
      status: "regular",
      createdAt: new Date("2026-01-01T10:00:00Z"),
      lastMessageAt: new Date("2026-01-05T12:00:00Z"), // Later updated!
      custom: { workspaceId: firstWorkspace.id },
      isRunning: false,
    };
    const newerThread: WorkspaceThreadItem = {
      id: "newer",
      remoteId: "newer",
      status: "regular",
      createdAt: new Date("2026-01-02T10:00:00Z"),
      lastMessageAt: new Date("2026-01-02T10:00:00Z"),
      custom: { workspaceId: firstWorkspace.id },
      isRunning: false,
    };

    const projection = workspaceThreadProjection({
      workspaces: [firstWorkspace],
      threadItems: [olderThread, newerThread],
      expandedWorkspaceIds: new Set([firstWorkspace.id]),
    });

    const group = projection.activeGroups[0];
    // Newer createdAt must stay at the top even though olderThread was updated more recently
    expect(group?.threads.map((t) => t.id)).toEqual(["newer", "older"]);
  });
});
