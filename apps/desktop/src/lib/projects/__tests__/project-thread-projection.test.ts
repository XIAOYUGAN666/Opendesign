import {
  projectThreadProjection,
  type ProjectThreadItem,
} from "@/lib/projects/project-thread-projection";

function makeProject(id: string, name: string) {
  return {
    id,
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
      syncPolicyVersion: 1,
      lastValidatedAt: null,
    },
    createdAt: null,
    updatedAt: null,
  };
}

function makeThread(
  id: string,
  custom: Record<string, unknown> | undefined,
  status: ProjectThreadItem["status"] = "regular",
): ProjectThreadItem {
  return {
    id,
    remoteId: id,
    status,
    custom,
    isRunning: false,
  };
}

const firstProject = makeProject(
  "11111111-1111-4111-8111-111111111111",
  "项目一",
);
const secondProject = makeProject(
  "22222222-2222-4222-8222-222222222222",
  "项目二",
);

describe("projectThreadProjection", () => {
  test("keeps projects closed independently, then previews twenty rows before step expansion", () => {
    const threads = Array.from({ length: 25 }, (_, index) =>
      makeThread(`thread-${index}`, { projectId: firstProject.id }),
    );
    const closed = projectThreadProjection({
      projects: [firstProject, secondProject],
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
    expect(closed.activeThreadGroupKey).toBe(`project:${firstProject.id}`);

    const preview = projectThreadProjection({
      projects: [firstProject],
      threadItems: threads,
      expandedProjectIds: new Set([firstProject.id]),
    }).activeGroups[0];
    expect(preview?.visibleThreads).toHaveLength(20);
    expect(preview?.hiddenLoadedCount).toBe(5);

    const stepExpanded = projectThreadProjection({
      projects: [firstProject],
      threadItems: threads,
      expandedProjectIds: new Set([firstProject.id]),
      projectVisibleLimits: new Map([[firstProject.id, 30]]),
    }).activeGroups[0];
    expect(stepExpanded?.visibleThreads).toHaveLength(25);
    expect(stepExpanded?.hiddenLoadedCount).toBe(0);

    const fullyExpanded = projectThreadProjection({
      projects: [firstProject],
      threadItems: threads,
      expandedProjectIds: new Set([firstProject.id]),
      fullyExpandedProjectIds: new Set([firstProject.id]),
    }).activeGroups[0];
    expect(fullyExpanded?.visibleThreads).toHaveLength(25);
    expect(fullyExpanded?.hiddenLoadedCount).toBe(0);
  });
});
