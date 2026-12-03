import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";

export const WORKSPACE_THREAD_INITIAL_LIMIT = 20;
export const WORKSPACE_THREAD_EXPAND_STEP = 20;
export const WORKSPACE_THREAD_PREVIEW_LIMIT = WORKSPACE_THREAD_INITIAL_LIMIT;
export const UNGROUPED_THREAD_GROUP_KEY = "ungrouped";

export type WorkspaceThreadItem = {
  readonly id: string;
  readonly remoteId: string | undefined;
  readonly externalId?: string | undefined;
  readonly title?: string | undefined;
  readonly lastMessageAt?: Date | undefined;
  readonly createdAt?: Date | undefined;
  readonly status: "archived" | "regular" | "new" | "deleted";
  readonly custom?: Record<string, unknown> | undefined;
  readonly isRunning?: boolean;
};

export function threadPreferenceId(thread: WorkspaceThreadItem): string {
  return thread.remoteId ?? thread.id;
}

export type WorkspaceThreadGroup = {
  readonly key: string;
  readonly label: string;
  readonly workspace: WorkspaceSummary | null;
  readonly threads: readonly WorkspaceThreadItem[];
  readonly visibleThreads: readonly WorkspaceThreadItem[];
  readonly hiddenLoadedCount: number;
  readonly expanded: boolean;
  readonly empty: boolean;
  readonly readOnly: boolean;
};

export type WorkspaceThreadProjection = {
  readonly activeGroups: readonly WorkspaceThreadGroup[];
  readonly pinnedThreads: readonly WorkspaceThreadItem[];
  readonly threadWorkspaceIds: ReadonlyMap<string, string>;
  readonly archivedThreads: readonly WorkspaceThreadItem[];
  readonly activeThreadGroupKey: string | null;
};

export type WorkspaceThreadProjectionInput = {
  readonly workspaces: readonly WorkspaceSummary[];
  readonly threadItems: readonly WorkspaceThreadItem[];
  readonly activeThreadId?: string;
  readonly expandedWorkspaceIds?: ReadonlySet<string>;
  readonly fullyExpandedWorkspaceIds?: ReadonlySet<string>;
  readonly workspaceVisibleLimits?: ReadonlyMap<string, number>;
  readonly pinnedThreadIds?: readonly string[];
  readonly threadGroups?: Readonly<Record<string, string | null>>;
};

function workspaceIdOf(thread: WorkspaceThreadItem): string | undefined {
  const value = thread.custom?.workspaceId;
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

function isDraftThread(thread: WorkspaceThreadItem): boolean {
  return thread.status === "new" && !thread.remoteId && !thread.isRunning;
}

function getThreadCreatedAtMs(thread: WorkspaceThreadItem): number | undefined {
  if (thread.createdAt instanceof Date) {
    const time = thread.createdAt.getTime();
    if (!Number.isNaN(time)) return time;
  }
  if (typeof thread.custom?.createdAt === "string") {
    const time = new Date(thread.custom.createdAt).getTime();
    if (!Number.isNaN(time)) return time;
  }
  if (thread.lastMessageAt instanceof Date) {
    const time = thread.lastMessageAt.getTime();
    if (!Number.isNaN(time)) return time;
  }
  return undefined;
}

function sortThreadsByCreatedAt(
  threads: readonly WorkspaceThreadItem[],
): WorkspaceThreadItem[] {
  return [...threads].sort((a, b) => {
    const aTime = getThreadCreatedAtMs(a);
    const bTime = getThreadCreatedAtMs(b);
    // The official Runtime inserts initialized local items before history, but
    // initialize() returns IDs only. Until fetch/list supplies server metadata,
    // preserve that precedence rather than inventing a Unix-epoch creation time.
    if (aTime === undefined || bTime === undefined) {
      return aTime === bTime ? 0 : aTime === undefined ? -1 : 1;
    }
    const diff = bTime - aTime;
    if (diff !== 0) return diff;
    return 0;
  });
}

function makeGroup(
  key: string,
  label: string,
  workspace: WorkspaceSummary | null,
  threads: readonly WorkspaceThreadItem[],
  expanded: boolean,
  fullyExpanded: boolean,
  limit: number,
  readOnly: boolean,
): WorkspaceThreadGroup {
  const sortedThreads = sortThreadsByCreatedAt(threads);
  const visibleThreads = !expanded
    ? []
    : fullyExpanded
      ? sortedThreads
      : sortedThreads.slice(0, limit);
  return {
    key,
    label,
    workspace,
    threads: sortedThreads,
    visibleThreads,
    hiddenLoadedCount: expanded
      ? Math.max(sortedThreads.length - visibleThreads.length, 0)
      : 0,
    expanded,
    empty: sortedThreads.length === 0,
    readOnly,
  };
}

export function workspaceThreadProjection({
  workspaces,
  threadItems,
  activeThreadId,
  expandedWorkspaceIds = new Set([UNGROUPED_THREAD_GROUP_KEY]),
  fullyExpandedWorkspaceIds = new Set<string>(),
  workspaceVisibleLimits,
  pinnedThreadIds = [],
  threadGroups = {},
}: WorkspaceThreadProjectionInput): WorkspaceThreadProjection {
  const listedWorkspaces = workspaces.filter(
    (workspace) => workspace.isListed && workspace.status !== "archived",
  );
  const workspaceById = new Map(
    listedWorkspaces.map((workspace) => [workspace.id, workspace]),
  );
  const activeThreads = threadItems.filter(
    (thread) =>
      thread.status !== "archived" &&
      thread.status !== "deleted" &&
      !isDraftThread(thread),
  );
  const archivedThreads = sortThreadsByCreatedAt(
    threadItems.filter((thread) => thread.status === "archived"),
  );
  const pinnedIds = new Set(pinnedThreadIds);
  const pinnedThreads: WorkspaceThreadItem[] = [];
  const ungrouped: WorkspaceThreadItem[] = [];
  const threadsByWorkspace = new Map<string, WorkspaceThreadItem[]>();
  const threadWorkspaceIds = new Map<string, string>();
  let activeThreadGroupKey: string | null = null;

  for (const thread of activeThreads) {
    const id = threadPreferenceId(thread);
    const workspaceId = Object.hasOwn(threadGroups, id)
      ? threadGroups[id]
      : workspaceIdOf(thread);
    const workspace = workspaceId ? workspaceById.get(workspaceId) : undefined;
    if (workspace) threadWorkspaceIds.set(thread.id, workspace.id);
    const pinned = pinnedIds.has(id);
    if (thread.id === activeThreadId) {
      activeThreadGroupKey = pinned
        ? "pinned"
        : workspace
          ? `workspace:${workspace.id}`
          : UNGROUPED_THREAD_GROUP_KEY;
    }

    if (pinned) {
      pinnedThreads.push(thread);
    } else if (!workspace) {
      ungrouped.push(thread);
    } else {
      const threads = threadsByWorkspace.get(workspace.id) ?? [];
      threads.push(thread);
      threadsByWorkspace.set(workspace.id, threads);
    }
  }

  const activeGroups = listedWorkspaces.map((workspace) => {
    const limit =
      workspaceVisibleLimits?.get(workspace.id) ??
      WORKSPACE_THREAD_INITIAL_LIMIT;
    return makeGroup(
      `workspace:${workspace.id}`,
      workspace.name,
      workspace,
      threadsByWorkspace.get(workspace.id) ?? [],
      expandedWorkspaceIds.has(workspace.id),
      fullyExpandedWorkspaceIds.has(workspace.id),
      limit,
      false,
    );
  });

  if (ungrouped.length > 0) {
    activeGroups.push(
      makeGroup(
        UNGROUPED_THREAD_GROUP_KEY,
        "未分组",
        null,
        ungrouped,
        expandedWorkspaceIds.has(UNGROUPED_THREAD_GROUP_KEY),
        fullyExpandedWorkspaceIds.has(UNGROUPED_THREAD_GROUP_KEY),
        workspaceVisibleLimits?.get(UNGROUPED_THREAD_GROUP_KEY) ??
          WORKSPACE_THREAD_INITIAL_LIMIT,
        false,
      ),
    );
  }
  return {
    activeGroups,
    pinnedThreads: sortThreadsByCreatedAt(pinnedThreads),
    threadWorkspaceIds,
    archivedThreads,
    activeThreadGroupKey,
  };
}
