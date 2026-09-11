import {
  parseApplicationPermissionProfile,
  parsePermissionProfileClientError,
} from "@/lib/agent-server/permission-profile-contract";

const record = {
  profile: "ask_user",
  revision: 1,
  schemaVersion: 1,
  updatedAt: "2026-09-11T00:00:00Z",
};

describe("application permission profile contract", () => {
  test("accepts only the exact frozen profile record", () => {
    expect(parseApplicationPermissionProfile(record)).toEqual(record);
  });

  test("rejects unknown profiles, invalid revision/schema/timestamp and extra data", () => {
    for (const invalid of [
      { ...record, profile: "auto" },
      { ...record, revision: 0 },
      { ...record, schemaVersion: 2 },
      { ...record, updatedAt: "2026-09-11T00:00:00" },
      { ...record, unexpected: true },
    ]) {
      expect(() => parseApplicationPermissionProfile(invalid)).toThrow(
        "Invalid application permission profile",
      );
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
