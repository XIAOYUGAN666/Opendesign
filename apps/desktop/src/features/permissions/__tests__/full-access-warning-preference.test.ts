import {
  acknowledgeFullAccessWarning,
  fullAccessWarningPreferenceKey,
  shouldShowFullAccessWarning,
} from "@/features/permissions/full-access-warning-preference";

describe("full access warning preference", () => {
  beforeEach(() => window.localStorage.clear());

  test("shows the warning until the current version is acknowledged", () => {
    expect(shouldShowFullAccessWarning()).toBe(true);

    acknowledgeFullAccessWarning();

    expect(shouldShowFullAccessWarning()).toBe(false);
  });

  test("fails closed for corrupt or obsolete browser storage", () => {
    window.localStorage.setItem(fullAccessWarningPreferenceKey, "not json");
    expect(shouldShowFullAccessWarning()).toBe(true);

    window.localStorage.setItem(
      fullAccessWarningPreferenceKey,
      JSON.stringify({
        schemaVersion: 0,
        acknowledgedAt: "2026-09-12T00:00:00Z",
      }),
    );
    expect(shouldShowFullAccessWarning()).toBe(true);
  });
});
