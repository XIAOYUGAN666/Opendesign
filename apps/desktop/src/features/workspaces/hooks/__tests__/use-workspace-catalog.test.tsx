import { act, renderHook, waitFor } from "@testing-library/react";

import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";
import { WorkspacesClientError } from "@/features/workspaces/workspaces-client";
import { useWorkspaceCatalog } from "@/features/workspaces/hooks/use-workspace-catalog";

const workspace = (
  id: string,
  status: WorkspaceSummary["status"],
): WorkspaceSummary => ({
  id,
  isListed: true,
  systemKey: null,
  name: id === "11111111-1111-4111-8111-111111111111" ? "活动项目" : "归档项目",
  kind: "managed",
  status,
  sortOrder: 0,
  primaryWorkspace: {
    id: "22222222-2222-4222-8222-222222222222",
    kind: "managed",
    displayName: "项目",
    displayPath: "…/项目",
    status: "active",
    bindingVersion: 1,
    syncPolicyVersion: 1,
    lastValidatedAt: "2026-09-10T00:00:00.000Z",
  },
  createdAt: "2026-09-10T00:00:00.000Z",
  updatedAt: "2026-09-10T00:00:00.000Z",
});

describe("useWorkspaceCatalog", () => {
  test("unlisted entries remain addressable and refresh failure keeps edit dialogs mounted", async () => {
    const hidden = { ...workspace("hidden", "active"), isListed: false };
    const visible = workspace("visible", "active");
    const client = {
      listWorkspaces: jest.fn().mockResolvedValueOnce([hidden, visible]),
    };
    const { result } = renderHook(() => useWorkspaceCatalog({ client }));
    await waitFor(() => expect(result.current.phase).toBe("ready"));
    expect(result.current.listedWorkspaces).toEqual([visible]);
    expect(result.current.byId.get("hidden")).toEqual(hidden);
    client.listWorkspaces.mockRejectedValueOnce(
      new WorkspacesClientError("apiUnavailable"),
    );
    await act(async () => {
      await expect(result.current.reload(true)).rejects.toThrow();
    });
    expect(result.current.phase).toBe("unavailable");
    expect(result.current.listedWorkspaces).toEqual([visible]);
  });
  test("owns loading and separates active and archived workspaces", async () => {
    const workspaces = [
      workspace("11111111-1111-4111-8111-111111111111", "active"),
      workspace("33333333-3333-4333-8333-333333333333", "archived"),
    ];
    const client = { listWorkspaces: jest.fn(async () => workspaces) };
    const { result } = renderHook(() => useWorkspaceCatalog({ client }));
    await waitFor(() => expect(result.current.phase).toBe("ready"));
    expect(result.current.activeWorkspaces).toEqual([workspaces[0]]);
    expect(result.current.archivedWorkspaces).toEqual([workspaces[1]]);
    expect(result.current.byId.get(workspaces[1].id)).toEqual(workspaces[1]);
  });

  test("exposes a safe unavailable state and retry action", async () => {
    const client = {
      listWorkspaces: jest
        .fn()
        .mockRejectedValueOnce(new WorkspacesClientError("apiUnavailable"))
        .mockResolvedValueOnce([]),
    };
    const { result } = renderHook(() => useWorkspaceCatalog({ client }));
    await waitFor(() => expect(result.current.phase).toBe("unavailable"));
    await result.current.reload();
    await waitFor(() => expect(result.current.phase).toBe("ready"));
    expect(result.current.error).toBeNull();
  });
});
