export const ARTIFACT_VISIBILITY_STORAGE_KEY = "chat.artifact-visibility.v1";

function storage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function readPersistedArtifactVisibility(): Record<string, boolean> {
  const currentStorage = storage();
  if (!currentStorage) return {};

  try {
    const serialized = currentStorage.getItem(ARTIFACT_VISIBILITY_STORAGE_KEY);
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

export function writePersistedArtifactVisibility(
  visibility: Record<string, boolean>,
): void {
  const currentStorage = storage();
  if (!currentStorage) return;

  try {
    if (Object.keys(visibility).length === 0) {
      currentStorage.removeItem(ARTIFACT_VISIBILITY_STORAGE_KEY);
      return;
    }

    currentStorage.setItem(
      ARTIFACT_VISIBILITY_STORAGE_KEY,
      JSON.stringify(visibility),
    );
  } catch {
    // Advisory UI preference only; blocking storage should never break layout.
  }
}
