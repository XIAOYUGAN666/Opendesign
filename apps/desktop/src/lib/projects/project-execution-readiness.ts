/**
 * The production gate is deliberately closed until E2B is connected. This
 * explicit browser-only fixture marker is the sole deterministic test seam.
 */
export function isBrowserProjectExecutionFixtureEnabled(): boolean {
  return (
    process.env.NODE_ENV === "development" &&
    process.env.NEXT_PUBLIC_BROWSER_DEV === "1" &&
    process.env.NEXT_PUBLIC_PROJECT_PREFLIGHT_FIXTURE === "1"
  );
}
