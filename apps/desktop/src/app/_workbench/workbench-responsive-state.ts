import { useSyncExternalStore } from "react";

export const WORKBENCH_NARROW_MEDIA_QUERY = "(max-width: 1199px)";

type MatchMedia = (query: string) => Pick<MediaQueryList, "matches">;

export function isArtifactPaneInitiallyOpen(matchMedia?: MatchMedia) {
  const query =
    matchMedia ??
    (typeof window === "undefined"
      ? undefined
      : window.matchMedia?.bind(window));
  return query ? !query(WORKBENCH_NARROW_MEDIA_QUERY).matches : true;
}

function getCompactLayoutSnapshot() {
  return window.matchMedia?.(WORKBENCH_NARROW_MEDIA_QUERY).matches ?? false;
}

function subscribeToCompactLayout(onStoreChange: () => void) {
  const mediaQuery = window.matchMedia?.(WORKBENCH_NARROW_MEDIA_QUERY);
  if (!mediaQuery) {
    return () => undefined;
  }

  mediaQuery.addEventListener("change", onStoreChange);
  return () => mediaQuery.removeEventListener("change", onStoreChange);
}

export function useWorkbenchCompactLayout() {
  return useSyncExternalStore(
    subscribeToCompactLayout,
    getCompactLayoutSnapshot,
    () => false,
  );
}
