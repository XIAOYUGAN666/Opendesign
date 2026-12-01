import {
  parseApiServerConnection,
  parseApiServerLifecycleSnapshot,
} from "@/lib/backend/lifecycle/api-server-contract";
import {
  parseWorkspaceList,
  parseWorkspaceSummary,
} from "@/features/workspaces/workspace-contract";

const publicAccessToken = "a".repeat(64);
const workspaceId = "11111111-1111-4111-8111-111111111111";
const bindingId = "22222222-2222-4222-8222-222222222222";
const timestamp = "2026-09-10T00:00:00.000Z";

const connection = {
  apiServerUrl: "http://127.0.0.1:8124",
  publicAccessToken,
};

const workspace = {
  id: workspaceId,
  isListed: true,
  systemKey: null,
  name: "结构审查",
  kind: "managed" as const,
  status: "active" as const,
  sortOrder: 0,
  primaryWorkspace: {
    id: bindingId,
    kind: "managed" as const,
    displayName: "结构审查",
    displayPath: "…/结构审查",
    status: "active" as const,
    bindingVersion: 1,
    syncPolicyVersion: 1,
    lastValidatedAt: timestamp,
  },
  createdAt: timestamp,
  updatedAt: timestamp,
};

describe("API Server and Workspace contracts", () => {
  test("accepts the exact safe public DTOs", () => {
    expect(parseApiServerConnection(connection)).toEqual(connection);
    expect(
      parseApiServerLifecycleSnapshot({ phase: "ready", connection }),
    ).toEqual({ phase: "ready", connection });
    expect(parseWorkspaceSummary(workspace)).toEqual(workspace);
    expect(parseWorkspaceList([workspace])).toEqual([workspace]);
  });

  test("rejects non-loopback URLs and malformed lifecycle payloads", () => {
    for (const value of [
      { ...connection, apiServerUrl: "http://localhost:8124" },
      { ...connection, apiServerUrl: "https://127.0.0.1:8124" },
      { ...connection, publicAccessToken: "not-a-token" },
      { ...connection, privateToken: "hidden" },
    ]) {
      expect(() => parseApiServerConnection(value)).toThrow(
        "Invalid API Server connection",
      );
    }
    expect(() =>
      parseApiServerLifecycleSnapshot({ phase: "ready", connection: {} }),
    ).toThrow("Invalid API Server lifecycle snapshot");
    expect(() => parseApiServerLifecycleSnapshot({ phase: "unknown" })).toThrow(
      "Invalid API Server lifecycle snapshot",
    );
  });

  test("rejects unknown, private, wildcard and invalid Workspace fields", () => {
    expect(() =>
      parseWorkspaceSummary({ ...workspace, canonicalRoot: "secret" }),
    ).toThrow("Invalid Workspace summary");
    expect(() => parseWorkspaceSummary({ ...workspace, status: "*" })).toThrow(
      "Invalid Workspace summary",
    );
    expect(() =>
      parseWorkspaceSummary({ ...workspace, kind: "other" }),
    ).toThrow("Invalid Workspace summary");
    expect(() =>
      parseWorkspaceSummary({
        ...workspace,
        primaryWorkspace: { ...workspace.primaryWorkspace, bindingVersion: 0 },
      }),
    ).toThrow("Invalid Workspace summary");
    expect(() =>
      parseWorkspaceSummary({
        ...workspace,
        primaryWorkspace: {
          ...workspace.primaryWorkspace,
          lastValidatedAt: "not-a-timestamp",
        },
      }),
    ).toThrow("Invalid Workspace summary");
  });
});
