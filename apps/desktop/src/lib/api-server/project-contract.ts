export type ProjectKind = "managed" | "linked";
export type ProjectStatus = "active" | "unavailable" | "archived";
export type WorkspaceBindingStatus =
  "active" | "unavailable" | "missing" | "changed" | "revoked";

export type WorkspaceBindingSummary = {
  readonly id: string;
  readonly kind: ProjectKind;
  readonly displayName: string;
  readonly displayPath: string;
  readonly status: WorkspaceBindingStatus;
  readonly bindingVersion: number;
  readonly syncPolicyVersion: number;
  readonly lastValidatedAt: string | null;
};

export type ProjectSummary = {
  readonly id: string;
  readonly systemKey: string | null;
  readonly name: string;
  readonly kind: ProjectKind;
  readonly status: ProjectStatus;
  readonly sortOrder: number;
  readonly primaryWorkspace: WorkspaceBindingSummary;
  readonly createdAt: string | null;
  readonly updatedAt: string | null;
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const PROJECT_KINDS: readonly ProjectKind[] = ["managed", "linked"];
const PROJECT_STATUSES: readonly ProjectStatus[] = [
  "active",
  "unavailable",
  "archived",
];
const BINDING_STATUSES: readonly WorkspaceBindingStatus[] = [
  "active",
  "unavailable",
  "missing",
  "changed",
  "revoked",
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(
  value: Record<string, unknown>,
  expectedKeys: readonly string[],
) {
  const keys = Object.keys(value);
  return (
    keys.length === expectedKeys.length &&
    expectedKeys.every((key) => Object.hasOwn(value, key))
  );
}

function isUuid(value: unknown): value is string {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}

function isNonNegativeInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function isTimestamp(value: unknown): value is string {
  return typeof value === "string" && !Number.isNaN(Date.parse(value));
}

function isOptionalTimestamp(value: unknown): value is string | null {
  return value === null || isTimestamp(value);
}

function isOneOf<T extends string>(
  value: unknown,
  candidates: readonly T[],
): value is T {
  return typeof value === "string" && candidates.includes(value as T);
}

function parseWorkspaceBinding(value: unknown): WorkspaceBindingSummary {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "id",
      "kind",
      "displayName",
      "displayPath",
      "status",
      "bindingVersion",
      "syncPolicyVersion",
      "lastValidatedAt",
    ]) ||
    !isUuid(value.id) ||
    !isOneOf(value.kind, PROJECT_KINDS) ||
    typeof value.displayName !== "string" ||
    value.displayName.length === 0 ||
    !/^…\/[^/\\]+$/u.test(value.displayPath as string) ||
    !isOneOf(value.status, BINDING_STATUSES) ||
    !isPositiveInteger(value.bindingVersion) ||
    !isPositiveInteger(value.syncPolicyVersion) ||
    !isOptionalTimestamp(value.lastValidatedAt)
  ) {
    throw new Error("Invalid Project summary");
  }

  return {
    id: value.id,
    kind: value.kind,
    displayName: value.displayName,
    displayPath: value.displayPath as string,
    status: value.status,
    bindingVersion: value.bindingVersion,
    syncPolicyVersion: value.syncPolicyVersion,
    lastValidatedAt: value.lastValidatedAt,
  };
}

export function parseProjectSummary(value: unknown): ProjectSummary {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "id",
      "systemKey",
      "name",
      "kind",
      "status",
      "sortOrder",
      "primaryWorkspace",
      "createdAt",
      "updatedAt",
    ]) ||
    !isUuid(value.id) ||
    !(
      value.systemKey === null ||
      (typeof value.systemKey === "string" && value.systemKey.length > 0)
    ) ||
    typeof value.name !== "string" ||
    value.name.length === 0 ||
    !isOneOf(value.kind, PROJECT_KINDS) ||
    !isOneOf(value.status, PROJECT_STATUSES) ||
    !isNonNegativeInteger(value.sortOrder) ||
    !isOptionalTimestamp(value.createdAt) ||
    !isOptionalTimestamp(value.updatedAt)
  ) {
    throw new Error("Invalid Project summary");
  }

  return {
    id: value.id,
    systemKey: value.systemKey,
    name: value.name,
    kind: value.kind,
    status: value.status,
    sortOrder: value.sortOrder,
    primaryWorkspace: parseWorkspaceBinding(value.primaryWorkspace),
    createdAt: value.createdAt,
    updatedAt: value.updatedAt,
  };
}

export function parseProjectList(value: unknown): readonly ProjectSummary[] {
  if (!Array.isArray(value)) {
    throw new Error("Invalid Project list");
  }
  try {
    return value.map(parseProjectSummary);
  } catch {
    throw new Error("Invalid Project list");
  }
}

export function assertProjectId(value: string): string {
  if (!isUuid(value)) throw new Error("Invalid Project id");
  return value;
}
