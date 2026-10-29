export const SIDEPANEL_VISIBILITY_STORAGE_KEY = "chat.sidepanel-visibility.v1";

function storage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function readPersistedSidePanelVisibility(): Record<string, boolean> {
  const currentStorage = storage();
  if (!currentStorage) return {};

  try {
    const serialized = currentStorage.getItem(SIDEPANEL_VISIBILITY_STORAGE_KEY);
    if (!serialized) return {};

    const parsed: unknown = JSON.parse(serialized);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return {};
    }

    return Object.fromEntries(
      Object.entries(parsed).filter(
        ([threadId, val]) =>
          typeof threadId === "string" &&
          threadId.length > 0 &&
          typeof val === "boolean",
      ),
    );
  } catch {
    return {};
  }
}

export function writePersistedSidePanelVisibility(
  visibility: Record<string, boolean>,
): void {
  const currentStorage = storage();
  if (!currentStorage) return;

  try {
    if (Object.keys(visibility).length === 0) {
      currentStorage.removeItem(SIDEPANEL_VISIBILITY_STORAGE_KEY);
      return;
    }

    currentStorage.setItem(
      SIDEPANEL_VISIBILITY_STORAGE_KEY,
      JSON.stringify(visibility),
    );
  } catch {
    // Advisory UI preference only; blocking storage should never break layout.
  }
}
