import {
  getThreadProjectMigrationStatus,
  MigrationStatusError,
  parseThreadProjectMigrationStatus,
} from "@/lib/agent-server/migration-status";

const uiAccessToken = "migration-ui-access-token";
const status = {
  schemaVersion: 1,
  status: "running" as const,
  legacyProjectId: "11111111-1111-4111-8111-111111111111",
  cursor: 4,
  scannedCount: 8,
  migratedCount: 6,
  skippedCount: 1,
  remainingCount: 1,
  lastErrorCode: null,
  startedAt: "2026-09-10T00:00:00.000Z",
  updatedAt: "2026-09-10T00:00:01.000Z",
  completedAt: null,
};

function jsonResponse(payload: unknown, statusCode = 200) {
  return {
    ok: statusCode >= 200 && statusCode < 300,
    status: statusCode,
    headers: { get: () => null },
    json: async () => payload,
  } as unknown as Response;
}

describe("thread Project migration status", () => {
  test("accepts the exact safe status contract", () => {
    expect(parseThreadProjectMigrationStatus(status)).toEqual(status);
    expect(() =>
      parseThreadProjectMigrationStatus({ ...status, rawError: "secret" }),
    ).toThrow(MigrationStatusError);
  });

  test("forwards only the Agent UI bearer to the status route", async () => {
    const fetchImpl = jest.fn(async () => jsonResponse(status));

    await expect(
      getThreadProjectMigrationStatus({
        agentServerUrl: "http://127.0.0.1:8123",
        uiAccessToken,
        fetchImpl,
      }),
    ).resolves.toEqual(status);
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://127.0.0.1:8123/application/migrations/thread-project-bindings",
      expect.objectContaining({
        method: "GET",
        headers: { Authorization: `Bearer ${uiAccessToken}` },
      }),
    );
  });

  test("maps unauthorized, unavailable, and malformed responses safely", async () => {
    await expect(
      getThreadProjectMigrationStatus({
        agentServerUrl: "http://127.0.0.1:8123",
        uiAccessToken,
        fetchImpl: jest.fn(async () => jsonResponse({}, 401)),
      }),
    ).rejects.toMatchObject({ category: "unauthorized" });

    await expect(
      getThreadProjectMigrationStatus({
        agentServerUrl: "http://127.0.0.1:8123",
        uiAccessToken,
        fetchImpl: jest.fn(async () => jsonResponse({}, 503)),
      }),
    ).rejects.toMatchObject({ category: "agentUnavailable" });

    await expect(
      getThreadProjectMigrationStatus({
        agentServerUrl: "http://127.0.0.1:8123",
        uiAccessToken,
        fetchImpl: jest.fn(async () => jsonResponse({ ...status, cursor: -1 })),
      }),
    ).rejects.toMatchObject({ category: "contractViolation" });
  });
});
