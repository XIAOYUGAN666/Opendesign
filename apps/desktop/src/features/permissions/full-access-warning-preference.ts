const STORAGE_KEY = "opendesign.full-access-warning.v1";
const SCHEMA_VERSION = 1;

type FullAccessWarningPreference = {
  readonly schemaVersion: 1;
  readonly acknowledgedAt: string;
};

function storage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

function isPreference(value: unknown): value is FullAccessWarningPreference {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const candidate = value as Record<string, unknown>;
  return (
    Object.keys(candidate).length === 2 &&
    candidate.schemaVersion === SCHEMA_VERSION &&
    typeof candidate.acknowledgedAt === "string" &&
    Number.isFinite(Date.parse(candidate.acknowledgedAt))
  );
}

/** Storage is advisory UI preference only; profile authority remains server-owned. */
export function shouldShowFullAccessWarning(): boolean {
  const currentStorage = storage();
  if (!currentStorage) return true;
  try {
    return !isPreference(
      JSON.parse(currentStorage.getItem(STORAGE_KEY) ?? "null"),
    );
  } catch {
    return true;
  }
}

export function acknowledgeFullAccessWarning(): void {
  const currentStorage = storage();
  if (!currentStorage) return;
  try {
    currentStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        schemaVersion: SCHEMA_VERSION,
        acknowledgedAt: new Date().toISOString(),
      } satisfies FullAccessWarningPreference),
    );
  } catch {
    // Storage is never an authority or a prerequisite for the profile mutation.
  }
}

export const fullAccessWarningPreferenceKey = STORAGE_KEY;
