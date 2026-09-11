import { invoke, isTauri } from "@tauri-apps/api/core";

import {
  parseApplicationPermissionProfileSnapshot,
  parsePermissionProfileClientError,
  parsePermissionProfilePublicError,
  type ApplicationPermissionProfile,
  type ApplicationPermissionProfileSnapshot,
  type PermissionProfile,
  type PermissionProfileClientError,
} from "./permission-profile-contract";

export type ApplicationPermissionProfileClient = {
  get(): Promise<ApplicationPermissionProfileSnapshot>;
  set(
    profile: PermissionProfile,
    expectedRevision: number,
  ): Promise<ApplicationPermissionProfileSnapshot>;
  reset(
    expectedRevision: number,
  ): Promise<ApplicationPermissionProfileSnapshot>;
};

export type ApplicationPermissionProfileClientSelectionOptions = {
  readonly e2eEnabled?: string;
  readonly nodeEnvironment?: string;
};

function contractViolation(): PermissionProfileClientError {
  return Object.freeze({ category: "contractViolation", retryable: true });
}

function safeError(value: unknown): PermissionProfileClientError {
  try {
    return parsePermissionProfilePublicError(value);
  } catch {
    return contractViolation();
  }
}

async function invokeRecord(
  command:
    | "get_application_permission_profile"
    | "set_application_permission_profile"
    | "reset_application_permission_profile",
  args?: Record<string, unknown>,
): Promise<ApplicationPermissionProfileSnapshot> {
  try {
    const value = args
      ? await invoke<unknown>(command, args)
      : await invoke<unknown>(command);
    return parseApplicationPermissionProfileSnapshot(value);
  } catch (error) {
    throw safeError(error);
  }
}

export function createTauriApplicationPermissionProfileClient(): ApplicationPermissionProfileClient {
  return {
    get() {
      return invokeRecord("get_application_permission_profile");
    },
    set(profile, expectedRevision) {
      return invokeRecord("set_application_permission_profile", {
        profile,
        expectedRevision,
      });
    },
    reset(expectedRevision) {
      return invokeRecord("reset_application_permission_profile", {
        expectedRevision,
      });
    },
  };
}

export function createBrowserDevelopmentUnavailablePermissionProfileClient(): ApplicationPermissionProfileClient {
  const unavailable = () =>
    Promise.reject(
      Object.freeze({
        category: "browserDevelopmentUnavailable" as const,
        retryable: false as const,
      }),
    );
  return {
    get: unavailable,
    set: unavailable,
    reset: unavailable,
  };
}

function createDeterministicE2ePermissionProfileClient(): ApplicationPermissionProfileClient {
  let record: ApplicationPermissionProfile = {
    profile: "ask_user",
    revision: 1,
    schemaVersion: 1,
    updatedAt: new Date().toISOString(),
  };
  const snapshot = () => ({
    record,
    transition: {
      schemaVersion: 1 as const,
      state: "ready" as const,
      targetProfile: null,
      errorCategory: null,
    },
  });
  const update = (
    profile: PermissionProfile,
    expectedRevision: number,
  ): Promise<ApplicationPermissionProfileSnapshot> => {
    if (expectedRevision !== record.revision) {
      return Promise.reject(
        Object.freeze({
          category: "PERMISSION_PROFILE_CONFLICT" as const,
          retryable: true as const,
        }),
      );
    }
    record = {
      profile,
      revision: record.revision + 1,
      schemaVersion: 1,
      updatedAt: new Date().toISOString(),
    };
    return Promise.resolve(snapshot());
  };
  return {
    get: () => Promise.resolve(snapshot()),
    set: update,
    reset: (expectedRevision) => update("ask_user", expectedRevision),
  };
}

export function createApplicationPermissionProfileClient({
  e2eEnabled = process.env.NEXT_PUBLIC_E2E,
  nodeEnvironment = process.env.NODE_ENV,
}: ApplicationPermissionProfileClientSelectionOptions = {}): ApplicationPermissionProfileClient {
  if (isTauri()) return createTauriApplicationPermissionProfileClient();
  if (e2eEnabled === "1" && nodeEnvironment === "development") {
    return createDeterministicE2ePermissionProfileClient();
  }
  return createBrowserDevelopmentUnavailablePermissionProfileClient();
}

export function asPermissionProfileClientError(
  value: unknown,
): PermissionProfileClientError {
  try {
    return parsePermissionProfileClientError(value);
  } catch {
    return contractViolation();
  }
}
