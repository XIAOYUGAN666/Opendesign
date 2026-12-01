import {
  parseApplicationPermissionProfileSnapshot,
  parsePermissionProfileClientError,
} from "@/features/permissions/permission-profile-contract";

const record = {
  profile: "ask_user",
  revision: 1,
  schemaVersion: 1,
  updatedAt: "2026-09-11T00:00:00Z",
};
const snapshot = {
  record,
};

describe("application permission profile contract", () => {
  test("accepts only the exact profile snapshot envelope", () => {
    expect(parseApplicationPermissionProfileSnapshot(snapshot)).toEqual(
      snapshot,
    );
  });

  test("rejects unknown profiles, invalid revision/schema/timestamp and extra data", () => {
    for (const invalid of [
      { ...snapshot, record: { ...record, profile: "auto" } },
      { ...snapshot, record: { ...record, revision: 0 } },
      { ...snapshot, record: { ...record, schemaVersion: 2 } },
      { ...snapshot, record: { ...record, updatedAt: "2026-09-11T00:00:00" } },
      { ...snapshot, transition: { unexpected: true } },
      {
        ...snapshot,
        transition: {
          state: "ready",
          targetProfile: "full_access",
        },
      },
      {
        ...snapshot,
        transition: {
          state: "recovery_required",
          errorCategory: null,
        },
      },
    ]) {
      expect(() =>
        parseApplicationPermissionProfileSnapshot(invalid),
      ).toThrow();
    }
  });

  test("accepts only safe server and browser-only errors", () => {
    expect(
      parsePermissionProfileClientError({
        category: "PERMISSION_PROFILE_CONFLICT",
        retryable: true,
      }),
    ).toEqual({
      category: "PERMISSION_PROFILE_CONFLICT",
      retryable: true,
    });
    expect(() =>
      parsePermissionProfileClientError({
        category: "SANDBOX_CLEANUP_REQUIRED",
        retryable: true,
      }),
    ).toThrow();
    expect(
      parsePermissionProfileClientError({
        category: "browserDevelopmentUnavailable",
        retryable: false,
      }),
    ).toEqual({
      category: "browserDevelopmentUnavailable",
      retryable: false,
    });
  });
});
