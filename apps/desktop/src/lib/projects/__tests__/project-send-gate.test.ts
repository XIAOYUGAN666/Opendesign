import { evaluateProjectSendGate } from "@/lib/projects/project-send-gate";

const project = {
  id: "11111111-1111-4111-8111-111111111111",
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
  projectId: project.id,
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

describe("evaluateProjectSendGate", () => {
  test.each([
    [
      "migrationState",
      { migrationState: "pending" as const },
      "MIGRATION_IN_PROGRESS",
    ],
    ["recovery", { recoveryRequired: true }, "RECOVERY_REQUIRED"],
    [
      "api",
      {
        apiState: {
          phase: "failed" as const,
          error: { category: "spawnFailed", retryable: true },
        },
      },
      "API_UNAVAILABLE",
    ],
    [
      "agent",
      {
        agentState: {
          phase: "failed" as const,
          error: { category: "spawnFailed", retryable: true },
        },
      },
      "AGENT_UNAVAILABLE",
    ],
    ["selection", { selection: null }, "PROJECT_REQUIRED"],
    [
      "archived",
      { project: { ...project, status: "archived" as const } },
      "PROJECT_ARCHIVED",
    ],
    [
      "unavailable",
      { project: { ...project, status: "unavailable" as const } },
      "PROJECT_UNAVAILABLE",
    ],
    [
      "binding",
      { selection: { ...selection, workspaceBindingVersion: 2 } },
      "WORKSPACE_BINDING_CHANGED",
    ],
    ["execution", {}, "E2B_UNAVAILABLE"],
  ] as const)(
    "returns the first blocking reason for %s",
    (_name, override, reasonCode) => {
      const result = evaluateProjectSendGate({
        apiState: readyApi,
        agentState: readyAgent,
        selection,
        project,
        ...override,
      });
      expect(result).toMatchObject({
        allowed: false,
        disabled: true,
        reasonCode,
      });
    },
  );

  test("allows only an explicitly ready execution environment", () => {
    expect(
      evaluateProjectSendGate({
        apiState: readyApi,
        agentState: readyAgent,
        selection,
        project,
        executionReady: true,
      }),
    ).toEqual({ allowed: true, disabled: false });
  });
});
