export type PermissionProfile = "ask_user" | "auto_review" | "full_access";

import type {
  ApplicationPermissionProfile,
  ApplicationPermissionProfileSnapshot,
} from "@/features/chat/generated/approval-contract";
export type {
  ApplicationPermissionProfile,
  ApplicationPermissionProfileSnapshot,
} from "@/features/chat/generated/approval-contract";

export type PermissionProfilePublicErrorCategory =
  "PERMISSION_PROFILE_UNAVAILABLE" | "PERMISSION_PROFILE_CONFLICT";

export type PermissionProfilePublicError = {
  readonly category: PermissionProfilePublicErrorCategory;
  readonly retryable: boolean;
};

export type PermissionProfileBrowserDevelopmentUnavailable = {
  readonly category: "browserDevelopmentUnavailable";
  readonly retryable: false;
};

export type PermissionProfileContractViolation = {
  readonly category: "contractViolation";
  readonly retryable: true;
};

export type PermissionProfileClientError =
  | PermissionProfilePublicError
  | PermissionProfileBrowserDevelopmentUnavailable
  | PermissionProfileContractViolation;

const PROFILES: readonly PermissionProfile[] = [
  "ask_user",
  "auto_review",
  "full_access",
];
const ERROR_CATEGORIES: readonly PermissionProfilePublicErrorCategory[] = [
  "PERMISSION_PROFILE_UNAVAILABLE",
  "PERMISSION_PROFILE_CONFLICT",
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(
  value: Record<string, unknown>,
  expectedKeys: readonly string[],
): boolean {
  const keys = Object.keys(value);
  return (
    keys.length === expectedKeys.length &&
    expectedKeys.every((key) => Object.hasOwn(value, key))
  );
}

function isUtcTimestamp(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const parsed = Date.parse(value);
  return Number.isFinite(parsed) && /T.*Z$/u.test(value);
}

export function parseApplicationPermissionProfile(
  value: unknown,
  minimumRevision = 1,
): ApplicationPermissionProfile {
  const profile = isRecord(value) ? value.profile : undefined;
  const revision = isRecord(value) ? value.revision : undefined;
  const schemaVersion = isRecord(value) ? value.schemaVersion : undefined;
  const updatedAt = isRecord(value) ? value.updatedAt : undefined;
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "profile",
      "revision",
      "schemaVersion",
      "updatedAt",
    ]) ||
    typeof profile !== "string" ||
    !PROFILES.includes(profile as PermissionProfile) ||
    typeof revision !== "number" ||
    !Number.isSafeInteger(revision) ||
    revision < minimumRevision ||
    schemaVersion !== 1 ||
    !isUtcTimestamp(updatedAt)
  ) {
    throw new Error("Invalid application permission profile");
  }

  return {
    profile: profile as PermissionProfile,
    revision,
    schemaVersion: 1,
    updatedAt,
  };
}

export function parseApplicationPermissionProfileSnapshot(
  value: unknown,
  minimumRevision = 1,
): ApplicationPermissionProfileSnapshot {
  if (!isRecord(value) || !hasExactKeys(value, ["record"])) {
    throw new Error("Invalid application permission profile snapshot");
  }
  return {
    record: parseApplicationPermissionProfile(value.record, minimumRevision),
  };
}

export function parsePermissionProfilePublicError(
  value: unknown,
): PermissionProfilePublicError {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["category", "retryable"]) ||
    typeof value.category !== "string" ||
    !ERROR_CATEGORIES.includes(
      value.category as PermissionProfilePublicErrorCategory,
    ) ||
    typeof value.retryable !== "boolean"
  ) {
    throw new Error("Invalid permission profile public error");
  }
  return {
    category: value.category as PermissionProfilePublicErrorCategory,
    retryable: value.retryable,
  };
}

export function parsePermissionProfileClientError(
  value: unknown,
): PermissionProfileClientError {
  try {
    return parsePermissionProfilePublicError(value);
  } catch {
    // Browser-only errors deliberately remain outside the Tauri IPC parser.
  }

  if (
    isRecord(value) &&
    hasExactKeys(value, ["category", "retryable"]) &&
    value.category === "browserDevelopmentUnavailable" &&
    value.retryable === false
  ) {
    return { category: "browserDevelopmentUnavailable", retryable: false };
  }

  if (
    isRecord(value) &&
    hasExactKeys(value, ["category", "retryable"]) &&
    value.category === "contractViolation" &&
    value.retryable === true
  ) {
    return { category: "contractViolation", retryable: true };
  }

  throw new Error("Invalid permission profile client error");
}
