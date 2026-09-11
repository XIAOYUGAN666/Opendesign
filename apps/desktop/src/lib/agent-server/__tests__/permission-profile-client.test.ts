jest.mock("@tauri-apps/api/core", () => ({
  invoke: jest.fn(),
  isTauri: jest.fn(),
}));

import { invoke, isTauri } from "@tauri-apps/api/core";

import {
  createApplicationPermissionProfileClient,
  createTauriApplicationPermissionProfileClient,
} from "@/lib/agent-server/permission-profile-client";

const mockInvoke = jest.mocked(invoke);
const mockIsTauri = jest.mocked(isTauri);
const record = {
  profile: "ask_user",
  revision: 1,
  schemaVersion: 1,
  updatedAt: "2026-09-11T00:00:00Z",
};
const snapshot = (nextRecord = record) => ({
  record: nextRecord,
  transition: {
    schemaVersion: 1 as const,
    state: "ready" as const,
    targetProfile: null,
    errorCategory: null,
  },
});

describe("application permission profile client", () => {
  beforeEach(() => {
    mockInvoke.mockReset();
    mockIsTauri.mockReset();
  });

  test("uses only the three fixed Tauri commands and parses their snapshots", async () => {
    mockInvoke
      .mockResolvedValueOnce(snapshot())
      .mockResolvedValueOnce(
        snapshot({ ...record, profile: "auto_review", revision: 2 }),
      )
      .mockResolvedValueOnce(snapshot({ ...record, revision: 3 }));
    const client = createTauriApplicationPermissionProfileClient();

    await expect(client.get()).resolves.toEqual(snapshot());
    await expect(client.set("auto_review", 1)).resolves.toEqual({
      ...snapshot({ ...record, profile: "auto_review", revision: 2 }),
    });
    await expect(client.reset(2)).resolves.toEqual(
      snapshot({ ...record, revision: 3 }),
    );
    expect(mockInvoke.mock.calls).toEqual([
      ["get_application_permission_profile"],
      [
        "set_application_permission_profile",
        {
          profile: "auto_review",
          expectedRevision: 1,
        },
      ],
      ["reset_application_permission_profile", { expectedRevision: 2 }],
    ]);
  });

  test("normal browser development fails closed without a profile HTTP client", async () => {
    mockIsTauri.mockReturnValue(false);
    const client = createApplicationPermissionProfileClient();

    await expect(client.get()).rejects.toEqual({
      category: "browserDevelopmentUnavailable",
      retryable: false,
    });
    expect(mockInvoke).not.toHaveBeenCalled();
  });

  test("uses an in-memory profile only in the deterministic E2E fixture", async () => {
    mockIsTauri.mockReturnValue(false);
    const client = createApplicationPermissionProfileClient({
      e2eEnabled: "1",
      nodeEnvironment: "development",
    });

    await expect(client.get()).resolves.toMatchObject({
      record: {
        profile: "ask_user",
        revision: 1,
        schemaVersion: 1,
      },
    });
    await expect(client.set("auto_review", 1)).resolves.toMatchObject({
      record: {
        profile: "auto_review",
        revision: 2,
        schemaVersion: 1,
      },
    });
    await expect(client.reset(2)).resolves.toMatchObject({
      record: {
        profile: "ask_user",
        revision: 3,
        schemaVersion: 1,
      },
    });
    expect(mockInvoke).not.toHaveBeenCalled();
  });
});
