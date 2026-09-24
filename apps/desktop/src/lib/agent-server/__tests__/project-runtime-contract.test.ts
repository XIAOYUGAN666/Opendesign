import {
  parseProjectExecutionReadiness,
  projectRuntimeReadinessUrl,
} from "@/lib/agent-server/project-runtime-contract";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "agent-ui-access-token",
};

const ready = {
  schemaVersion: 1,
  projectId: "11111111-1111-4111-8111-111111111111",
  workspaceBindingVersion: 1,
  ready: true,
  reason: null,
  occupiedThreadId: null,
  changeSetId: null,
  expiresAt: null,
};

describe("Project runtime contract", () => {
  test("accepts only a strict ready response and canonical request URL", () => {
    expect(parseProjectExecutionReadiness(ready)).toEqual(ready);
    expect(
      projectRuntimeReadinessUrl(
        connection,
        ready.projectId,
        ready.workspaceBindingVersion,
      ),
    ).toBe(
      "http://127.0.0.1:8123/project-runtime/projects/11111111-1111-4111-8111-111111111111/readiness?bindingVersion=1",
    );
  });

  test.each([
    { ...ready, unexpected: true },
    { ...ready, ready: false, reason: "SANDBOX_CLEANUP_REQUIRED" },
    { ...ready, ready: false, reason: null },
    { ...ready, projectId: "not-a-uuid" },
    { ...ready, expiresAt: "not-a-timestamp" },
  ])("rejects unknown or contradictory readiness %#", (value) => {
    expect(() => parseProjectExecutionReadiness(value)).toThrow(
      "Invalid Project execution readiness",
    );
  });

  test("adds the selected Thread only when it is available", () => {
    expect(
      projectRuntimeReadinessUrl(
        connection,
        ready.projectId,
        ready.workspaceBindingVersion,
        "33333333-3333-4333-8333-333333333333",
      ),
    ).toBe(
      "http://127.0.0.1:8123/project-runtime/projects/11111111-1111-4111-8111-111111111111/readiness?bindingVersion=1&threadId=33333333-3333-4333-8333-333333333333",
    );
  });
});
