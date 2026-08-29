export const WORKBENCH_NARROW_MEDIA_QUERY = "(max-width: 1199px)";

type MatchMedia = (query: string) => Pick<MediaQueryList, "matches">;

export function isArtifactPaneInitiallyOpen(matchMedia?: MatchMedia) {
  const query = matchMedia ?? window.matchMedia?.bind(window);
  return query ? !query(WORKBENCH_NARROW_MEDIA_QUERY).matches : true;
}
