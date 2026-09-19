import type { ProjectSummary } from "@/lib/api-server/project-contract";

export const PROJECT_THREAD_INITIAL_LIMIT = 20;
export const PROJECT_THREAD_EXPAND_STEP = 10;
export const PROJECT_THREAD_PREVIEW_LIMIT = PROJECT_THREAD_INITIAL_LIMIT;

export type ProjectThreadItem = {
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

export type ProjectThreadGroup = {
  readonly key: string;
  readonly label: string;
  readonly project: ProjectSummary | null;
  readonly threads: readonly ProjectThreadItem[];
  readonly visibleThreads: readonly ProjectThreadItem[];
  readonly hiddenLoadedCount: number;
  readonly expanded: boolean;
  readonly empty: boolean;
  readonly readOnly: boolean;
};

export type ProjectThreadProjection = {
  readonly activeGroups: readonly ProjectThreadGroup[];
  readonly archivedThreads: readonly ProjectThreadItem[];
  readonly activeThreadGroupKey: string | null;
};

export type ProjectThreadProjectionInput = {
  readonly projects: readonly ProjectSummary[];
  readonly threadItems: readonly ProjectThreadItem[];
  readonly activeThreadId?: string;
  readonly expandedProjectIds?: ReadonlySet<string>;
  readonly fullyExpandedProjectIds?: ReadonlySet<string>;
  readonly projectVisibleLimits?: ReadonlyMap<string, number>;
};

function projectIdOf(thread: ProjectThreadItem): string | undefined {
  const value = thread.custom?.projectId;
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

function isDraftThread(thread: ProjectThreadItem): boolean {
  return thread.status === "new" && !thread.remoteId && !thread.isRunning;
}

function getThreadCreatedAtMs(thread: ProjectThreadItem): number {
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
  return 0;
}

function sortThreadsByCreatedAt(
  threads: readonly ProjectThreadItem[],
): ProjectThreadItem[] {
  return [...threads].sort((a, b) => {
    const diff = getThreadCreatedAtMs(b) - getThreadCreatedAtMs(a);
    if (diff !== 0) return diff;
    return 0;
  });
}

function makeGroup(
  key: string,
  label: string,
  project: ProjectSummary | null,
  threads: readonly ProjectThreadItem[],
  expanded: boolean,
  fullyExpanded: boolean,
  limit: number,
  readOnly: boolean,
): ProjectThreadGroup {
  const sortedThreads = sortThreadsByCreatedAt(threads);
  const visibleThreads = !expanded
    ? []
    : fullyExpanded
      ? sortedThreads
      : sortedThreads.slice(0, limit);
  return {
    key,
    label,
    project,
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

export function projectThreadProjection({
  projects,
  threadItems,
  activeThreadId,
  expandedProjectIds = new Set<string>(),
  fullyExpandedProjectIds = new Set<string>(),
  projectVisibleLimits,
}: ProjectThreadProjectionInput): ProjectThreadProjection {
  const projectById = new Map(projects.map((project) => [project.id, project]));
  const activeThreads = threadItems.filter(
    (thread) =>
      thread.status !== "archived" &&
      thread.status !== "deleted" &&
      !isDraftThread(thread),
  );
  const archivedThreads = sortThreadsByCreatedAt(
    threadItems.filter((thread) => thread.status === "archived"),
  );
  const activeThread = threadItems.find(
    (thread) => thread.id === activeThreadId,
  );
  const activeThreadProjectId = activeThread
    ? projectIdOf(activeThread)
    : undefined;
  const activeGroups = projects.map((project) => {
    const limit =
      projectVisibleLimits?.get(project.id) ?? PROJECT_THREAD_INITIAL_LIMIT;
    return makeGroup(
      `project:${project.id}`,
      project.name,
      project,
      activeThreads.filter((thread) => projectIdOf(thread) === project.id),
      expandedProjectIds.has(project.id),
      fullyExpandedProjectIds.has(project.id),
      limit,
      false,
    );
  });

  return {
    activeGroups,
    archivedThreads,
    activeThreadGroupKey:
      activeThread && activeThread.status !== "archived"
        ? activeThreadProjectId && projectById.has(activeThreadProjectId)
          ? `project:${activeThreadProjectId}`
          : null
        : null,
  };
}
