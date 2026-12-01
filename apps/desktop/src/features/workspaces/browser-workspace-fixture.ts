import type { WorkspaceFolderSelection } from "./desktop-client";

const FIXTURE_INTENT_ID = "77777777-7777-4777-8777-777777777777";

/**
 * Browser-only deterministic picker used by the Playwright fixture. It
 * returns a safe display path and an intent id; no local path crosses the UI.
 */
export function createBrowserWorkspaceFixturePicker(): () => Promise<WorkspaceFolderSelection> {
  return async () => {
    const cancelled =
      typeof window !== "undefined" &&
      new URLSearchParams(window.location.search).get("e2ePicker") === "cancel";
    if (cancelled) return { outcome: "cancelled" };

    return {
      outcome: "selected",
      intent: {
        id: FIXTURE_INTENT_ID,
        displayName: "browser-fixture",
        displayPath: "…/browser-fixture",
        expiresAt: "2099-01-01T00:00:00.000Z",
      },
    };
  };
}
