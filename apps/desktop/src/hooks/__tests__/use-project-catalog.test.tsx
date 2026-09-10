import { renderHook, waitFor } from "@testing-library/react";

import type { ProjectSummary } from "@/lib/api-server/project-contract";
import { ProjectsClientError } from "@/lib/api-server/projects-client";
import { useProjectCatalog } from "@/hooks/use-project-catalog";

const project = (
  id: string,
  status: ProjectSummary["status"],
): ProjectSummary => ({
  id,
  systemKey: null,
  name: id === "11111111-1111-4111-8111-111111111111" ? "活动项目" : "归档项目",
  kind: "managed",
  status,
  sortOrder: 0,
  primaryWorkspace: {
    id: "22222222-2222-4222-8222-222222222222",
    kind: "managed",
    displayName: "工作区",
    displayPath: "…/工作区",
    status: "active",
    bindingVersion: 1,
    syncPolicyVersion: 1,
    lastValidatedAt: "2026-09-10T00:00:00.000Z",
  },
  createdAt: "2026-09-10T00:00:00.000Z",
  updatedAt: "2026-09-10T00:00:00.000Z",
});

describe("useProjectCatalog", () => {
  test("owns loading and separates active and archived projects", async () => {
    const projects = [
      project("11111111-1111-4111-8111-111111111111", "active"),
      project("33333333-3333-4333-8333-333333333333", "archived"),
    ];
    const client = { listProjects: jest.fn(async () => projects) };
    const { result } = renderHook(() => useProjectCatalog({ client }));
    await waitFor(() => expect(result.current.phase).toBe("ready"));
    expect(result.current.activeProjects).toEqual([projects[0]]);
    expect(result.current.archivedProjects).toEqual([projects[1]]);
    expect(result.current.byId.get(projects[1].id)).toEqual(projects[1]);
  });

  test("exposes a safe unavailable state and retry action", async () => {
    const client = {
      listProjects: jest
        .fn()
        .mockRejectedValueOnce(new ProjectsClientError("apiUnavailable"))
        .mockResolvedValueOnce([]),
    };
    const { result } = renderHook(() => useProjectCatalog({ client }));
    await waitFor(() => expect(result.current.phase).toBe("unavailable"));
    await result.current.reload();
    await waitFor(() => expect(result.current.phase).toBe("ready"));
    expect(result.current.error).toBeNull();
  });
});
