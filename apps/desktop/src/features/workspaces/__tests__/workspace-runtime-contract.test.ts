import {
  parseWorkspaceExecutionReadiness,
  workspaceRuntimeReadinessUrl,
} from "@/features/workspaces/workspace-runtime-contract";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "agent-ui-access-token",
};

const ready = {
  schemaVersion: 1,
  workspaceId: "11111111-1111-4111-8111-111111111111",
  workspaceBindingVersion: 1,
  ready: true,
  reason: null,
  occupiedThreadId: null,
  changeSetId: null,
  expiresAt: null,
};

describe("Workspace runtime contract", () => {
  test("accepts only a strict ready response and canonical request URL", () => {
    expect(parseWorkspaceExecutionReadiness(ready)).toEqual(ready);
    expect(
      workspaceRuntimeReadinessUrl(
        connection,
        ready.workspaceId,
        ready.workspaceBindingVersion,
      ),
    ).toBe(
      "http://127.0.0.1:8123/workspace-runtime/workspaces/11111111-1111-4111-8111-111111111111/readiness?bindingVersion=1",
    );
  });

  test.each([
    { ...ready, unexpected: true },
    { ...ready, ready: false, reason: "SANDBOX_CLEANUP_REQUIRED" },
    { ...ready, ready: false, reason: null },
    { ...ready, workspaceId: "not-a-uuid" },
    { ...ready, expiresAt: "not-a-timestamp" },
  ])("rejects unknown or contradictory readiness %#", (value) => {
    expect(() => parseWorkspaceExecutionReadiness(value)).toThrow(
      "Invalid Workspace execution readiness",
    );
  });

  test("adds the selected Thread only when it is available", () => {
    expect(
      workspaceRuntimeReadinessUrl(
        connection,
        ready.workspaceId,
        ready.workspaceBindingVersion,
        "33333333-3333-4333-8333-333333333333",
      ),
    ).toBe(
      "http://127.0.0.1:8123/workspace-runtime/workspaces/11111111-1111-4111-8111-111111111111/readiness?bindingVersion=1&threadId=33333333-3333-4333-8333-333333333333",
    );
  });
});
