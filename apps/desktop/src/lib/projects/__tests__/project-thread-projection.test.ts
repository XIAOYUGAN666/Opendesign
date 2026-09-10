import {
  projectThreadProjection,
  type ProjectThreadItem,
} from "@/lib/projects/project-thread-projection";

function makeProject(
  id: string,
  name: string,
  options: { systemKey?: string | null } = {},
) {
  return {
    id,
    systemKey: options.systemKey ?? null,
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
  test("keeps projects closed independently, then previews five rows before an explicit full expansion", () => {
    const threads = Array.from({ length: 6 }, (_, index) =>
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
    expect(preview?.visibleThreads).toHaveLength(5);
    expect(preview?.hiddenLoadedCount).toBe(1);

    const fullyExpanded = projectThreadProjection({
      projects: [firstProject],
      threadItems: threads,
      expandedProjectIds: new Set([firstProject.id]),
      fullyExpandedProjectIds: new Set([firstProject.id]),
    }).activeGroups[0];
    expect(fullyExpanded?.visibleThreads).toHaveLength(6);
    expect(fullyExpanded?.hiddenLoadedCount).toBe(0);
  });

  test("separates migration, unknown-project and archived rows without changing items", () => {
    const legacy = makeThread("legacy", undefined);
    const unknown = makeThread("unknown", {
      projectId: "44444444-4444-4444-8444-444444444444",
    });
    const archived = makeThread(
      "archived",
      { projectId: firstProject.id },
      "archived",
    );
    const result = projectThreadProjection({
      projects: [firstProject],
      threadItems: [legacy, unknown, archived],
    });

    expect(result.activeGroups).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          key: "legacy-migration",
          readOnly: true,
          threads: [legacy],
        }),
        expect.objectContaining({
          key: "project-unavailable",
          readOnly: true,
          threads: [unknown],
        }),
      ]),
    );
    expect(result.archivedThreads).toEqual([archived]);
    expect(result.activeThreadGroupKey).toBeNull();
  });

  test("labels the system project safely when an ordinary project has the same name", () => {
    const system = makeProject(
      "55555555-5555-4555-8555-555555555555",
      "系统项目",
      { systemKey: "legacy-default" },
    );
    const ordinary = makeProject(
      "66666666-6666-4666-8666-666666666666",
      "系统项目",
    );
    const groups = projectThreadProjection({
      projects: [system, ordinary],
      threadItems: [],
    }).activeGroups;
    expect(groups.map((group) => group.label)).toEqual([
      "OpenDesign（默认）",
      "系统项目",
    ]);
  });
});
