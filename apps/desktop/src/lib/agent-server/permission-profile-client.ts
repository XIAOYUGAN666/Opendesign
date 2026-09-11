import { invoke, isTauri } from "@tauri-apps/api/core";

import {
  parseApplicationPermissionProfile,
  parsePermissionProfileClientError,
  parsePermissionProfilePublicError,
  type ApplicationPermissionProfile,
  type PermissionProfile,
  type PermissionProfileClientError,
} from "./permission-profile-contract";

export type ApplicationPermissionProfileClient = {
  get(): Promise<ApplicationPermissionProfile>;
  set(
    profile: PermissionProfile,
    expectedRevision: number,
  ): Promise<ApplicationPermissionProfile>;
  reset(expectedRevision: number): Promise<ApplicationPermissionProfile>;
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
): Promise<ApplicationPermissionProfile> {
  try {
    const value = args
      ? await invoke<unknown>(command, args)
      : await invoke<unknown>(command);
    return parseApplicationPermissionProfile(value);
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

export function createApplicationPermissionProfileClient(): ApplicationPermissionProfileClient {
  return isTauri()
    ? createTauriApplicationPermissionProfileClient()
    : createBrowserDevelopmentUnavailablePermissionProfileClient();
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
