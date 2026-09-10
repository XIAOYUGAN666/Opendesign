import type { ProjectSummary } from "@/lib/api-server/project-contract";

export const PROJECT_THREAD_PREVIEW_LIMIT = 5;

export type ProjectThreadItem = {
  readonly id: string;
  readonly remoteId: string | undefined;
  readonly externalId?: string | undefined;
  readonly title?: string | undefined;
  readonly lastMessageAt?: Date | undefined;
  readonly status: "archived" | "regular" | "new" | "deleted";
  readonly custom?: Record<string, unknown> | undefined;
  readonly isRunning?: boolean;
};

export type ProjectThreadGroupKind = "project" | "legacy" | "unavailable";

export type ProjectThreadGroup = {
  readonly key: string;
  readonly kind: ProjectThreadGroupKind;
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
};

function projectIdOf(thread: ProjectThreadItem): string | undefined {
  const value = thread.custom?.projectId;
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

function systemProjectLabel(
  project: ProjectSummary,
  projects: readonly ProjectSummary[],
): string {
  if (project.systemKey !== "legacy-default") return project.name;
  const ordinaryProjectHasSameName = projects.some(
    (candidate) =>
      candidate.id !== project.id &&
      candidate.systemKey !== "legacy-default" &&
      candidate.name === project.name,
  );
  return ordinaryProjectHasSameName ? "OpenDesign（默认）" : "OpenDesign";
}

function makeGroup(
  key: string,
  kind: ProjectThreadGroupKind,
  label: string,
  project: ProjectSummary | null,
  threads: readonly ProjectThreadItem[],
  expanded: boolean,
  fullyExpanded: boolean,
  readOnly: boolean,
): ProjectThreadGroup {
  const visibleThreads = !expanded
    ? []
    : fullyExpanded
      ? [...threads]
      : threads.slice(0, PROJECT_THREAD_PREVIEW_LIMIT);
  return {
    key,
    kind,
    label,
    project,
    threads: [...threads],
    visibleThreads,
    hiddenLoadedCount: expanded
      ? Math.max(threads.length - visibleThreads.length, 0)
      : 0,
    expanded,
    empty: threads.length === 0,
    readOnly,
  };
}

export function projectThreadProjection({
  projects,
  threadItems,
  activeThreadId,
  expandedProjectIds = new Set<string>(),
  fullyExpandedProjectIds = new Set<string>(),
}: ProjectThreadProjectionInput): ProjectThreadProjection {
  const projectById = new Map(projects.map((project) => [project.id, project]));
  const activeThreads = threadItems.filter(
    (thread) => thread.status !== "archived",
  );
  const archivedThreads = threadItems
    .filter((thread) => thread.status === "archived")
    .map((thread) => thread);
  const threadsByProject = new Map<string, ProjectThreadItem[]>();
  const legacyThreads: ProjectThreadItem[] = [];
  const unavailableThreads: ProjectThreadItem[] = [];

  for (const thread of activeThreads) {
    const projectId = projectIdOf(thread);
    if (!projectId) {
      legacyThreads.push(thread);
      continue;
    }
    if (!projectById.has(projectId)) {
      unavailableThreads.push(thread);
      continue;
    }
    const group = threadsByProject.get(projectId) ?? [];
    group.push(thread);
    threadsByProject.set(projectId, group);
  }

  const activeThread = threadItems.find(
    (thread) => thread.id === activeThreadId,
  );
  const activeThreadProjectId = activeThread
    ? projectIdOf(activeThread)
    : undefined;
  const activeGroups = projects.map((project) =>
    makeGroup(
      `project:${project.id}`,
      "project",
      systemProjectLabel(project, projects),
      project,
      threadsByProject.get(project.id) ?? [],
      expandedProjectIds.has(project.id),
      fullyExpandedProjectIds.has(project.id),
      false,
    ),
  );

  if (legacyThreads.length > 0) {
    activeGroups.push(
      makeGroup(
        "legacy-migration",
        "legacy",
        "正在迁移",
        null,
        legacyThreads,
        true,
        true,
        true,
      ),
    );
  }
  if (unavailableThreads.length > 0) {
    activeGroups.push(
      makeGroup(
        "project-unavailable",
        "unavailable",
        "项目不可用",
        null,
        unavailableThreads,
        true,
        true,
        true,
      ),
    );
  }

  return {
    activeGroups,
    archivedThreads,
    activeThreadGroupKey:
      activeThread && activeThread.status !== "archived"
        ? activeThreadProjectId
          ? projectById.has(activeThreadProjectId)
            ? `project:${activeThreadProjectId}`
            : "project-unavailable"
          : "legacy-migration"
        : null,
  };
}
