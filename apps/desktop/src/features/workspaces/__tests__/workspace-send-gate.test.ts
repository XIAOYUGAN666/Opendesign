import { evaluateWorkspaceSendGate } from "@/features/workspaces/workspace-send-gate";

const workspace = {
  id: "11111111-1111-4111-8111-111111111111",
  isListed: true,
  systemKey: null,
  name: "项目",
  kind: "managed" as const,
  status: "active" as const,
  sortOrder: 0,
  primaryWorkspace: {
    id: "22222222-2222-4222-8222-222222222222",
    kind: "managed" as const,
    displayName: "项目",
    displayPath: "…/项目",
    status: "active" as const,
    bindingVersion: 1,
    syncPolicyVersion: 1,
    lastValidatedAt: "2026-09-10T00:00:00.000Z",
  },
  createdAt: "2026-09-10T00:00:00.000Z",
  updatedAt: "2026-09-10T00:00:00.000Z",
};

const selection = {
  workspaceId: workspace.id,
  workspaceBindingVersion: 1,
};
const readyApi = {
  phase: "ready" as const,
  connection: {
    apiServerUrl: "http://127.0.0.1:8124",
    publicAccessToken: "a".repeat(64),
  },
};
const readyAgent = {
  phase: "ready" as const,
  connection: {
    agentServerUrl: "http://127.0.0.1:8123",
    assistantId: "agent" as const,
    uiAccessToken: "agent-ui-access-token",
  },
};
const readyExecution = {
  schemaVersion: 1 as const,
  workspaceId: workspace.id,
  workspaceBindingVersion: 1,
  ready: true,
  reason: null,
  occupiedThreadId: null,
  changeSetId: null,
  expiresAt: null,
};
const readyProfile = {
  phase: "ready" as const,
  record: {
    profile: "ask_user" as const,
    revision: 1,
    schemaVersion: 1 as const,
    updatedAt: "2026-09-11T00:00:00Z",
  },
  snapshot: {
    record: {
      profile: "ask_user" as const,
      revision: 1,
      schemaVersion: 1 as const,
      updatedAt: "2026-09-11T00:00:00Z",
    },
  },
};

describe("evaluateWorkspaceSendGate", () => {
  test.each([
    ["recovery", { recoveryRequired: true }, "RECOVERY_REQUIRED"],
    [
      "api",
      {
        apiState: {
          phase: "failed" as const,
          error: { category: "spawnFailed", retryable: true },
        },
      },
      "CATALOG_UNAVAILABLE",
    ],
    [
      "agent",
      {
        agentState: {
          phase: "failed" as const,
          error: { category: "spawnFailed", retryable: true },
        },
      },
      "EXECUTION_UNAVAILABLE",
    ],
    ["selection", { selection: null }, "WORKSPACE_REQUIRED"],
    [
      "archived",
      { workspace: { ...workspace, status: "archived" as const } },
      "WORKSPACE_ARCHIVED",
    ],
    [
      "unavailable",
      { workspace: { ...workspace, status: "unavailable" as const } },
      "WORKSPACE_UNAVAILABLE",
    ],
    [
      "binding",
      { selection: { ...selection, workspaceBindingVersion: 2 } },
      "WORKSPACE_BINDING_CHANGED",
    ],
  ] as const)(
    "returns the first blocking reason for %s",
    (_name, override, reasonCode) => {
      const result = evaluateWorkspaceSendGate({
        apiState: readyApi,
        agentState: readyAgent,
        selection,
        workspace,
        execution: readyExecution,
        permissionProfile: readyProfile,
        ...override,
      });
      expect(result).toMatchObject({
        allowed: false,
        disabled: true,
        reasonCode,
      });
    },
  );

  test.each([
    "WORKSPACE_SYNC_CONFLICT",
    "WORKSPACE_APPLY_RECOVERY_REQUIRED",
  ] as const)(
    "blocks on the selected Thread's actionable state %s",
    (reason) => {
      expect(
        evaluateWorkspaceSendGate({
          apiState: readyApi,
          agentState: readyAgent,
          selection,
          workspace,
          execution: { ...readyExecution, ready: false, reason },
          permissionProfile: readyProfile,
        }),
      ).toMatchObject({ reasonCode: reason });
    },
  );

  test("allows pure Workspace chat while execution readiness is loading", () => {
    expect(
      evaluateWorkspaceSendGate({
        apiState: readyApi,
        agentState: readyAgent,
        selection,
        workspace,
        execution: null,
        permissionProfile: readyProfile,
      }),
    ).toEqual({ allowed: true, disabled: false });
  });

  test("allows only a typed server-ready execution environment", () => {
    expect(
      evaluateWorkspaceSendGate({
        apiState: readyApi,
        agentState: readyAgent,
        selection,
        workspace,
        execution: readyExecution,
        permissionProfile: readyProfile,
      }),
    ).toEqual({ allowed: true, disabled: false });
  });

  test("fails closed on profile loading, unavailability, saving before Workspace checks", () => {
    for (const permissionProfile of [
      { phase: "loading" as const },
      {
        phase: "unavailable" as const,
        record: null,
        snapshot: null,
        error: {
          category: "PERMISSION_PROFILE_UNAVAILABLE" as const,
          retryable: true,
        },
      },
      {
        phase: "updating" as const,
        record: readyProfile.record,
        snapshot: readyProfile.snapshot,
      },
    ]) {
      expect(
        evaluateWorkspaceSendGate({
          apiState: readyApi,
          agentState: readyAgent,
          selection: null,
          workspace: null,
          execution: null,
          permissionProfile,
        }),
      ).toMatchObject({
        allowed: false,
        disabled: true,
      });
    }
  });

  test("allows a ready authoritative Full Access snapshot", () => {
    expect(
      evaluateWorkspaceSendGate({
        apiState: readyApi,
        agentState: readyAgent,
        selection,
        workspace,
        execution: readyExecution,
        permissionProfile: {
          ...readyProfile,
          record: { ...readyProfile.record, profile: "full_access" },
          snapshot: {
            ...readyProfile.snapshot,
            record: { ...readyProfile.snapshot.record, profile: "full_access" },
          },
        },
      }),
    ).toEqual({ allowed: true, disabled: false });
  });
});
