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
    | "reset_application_permission_profile"
    | "get_thread_permission_profile"
    | "set_thread_permission_profile",
  args?: Record<string, unknown>,
): Promise<ApplicationPermissionProfileSnapshot> {
  try {
    const value = args
      ? await invoke<unknown>(command, args)
      : await invoke<unknown>(command);
    return parseApplicationPermissionProfileSnapshot(
      value,
      command === "get_thread_permission_profile" ? 0 : 1,
    );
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

export function createConversationPermissionSelections() {
  const application = createApplicationPermissionProfileClient();
  const drafts = new Map<string, ApplicationPermissionProfile>();
  const browserThreads = new Map<string, ApplicationPermissionProfile>();
  const inherit = async () => ({
    record: { ...(await application.get()).record, revision: 0 },
  });
  const save = async (
    records: Map<string, ApplicationPermissionProfile>,
    id: string,
    profile: PermissionProfile,
    expectedRevision: number,
  ) => {
    const current = records.get(id)?.revision ?? 0;
    if (current !== expectedRevision)
      throw { category: "PERMISSION_PROFILE_CONFLICT", retryable: true };
    const record: ApplicationPermissionProfile = {
      profile,
      revision: current + 1,
      schemaVersion: 1,
      updatedAt: new Date().toISOString(),
    };
    records.set(id, record);
    return { record };
  };
  const thread = (id: string): ApplicationPermissionProfileClient => {
    const set = (profile: PermissionProfile, expectedRevision: number) =>
      isTauri()
        ? invokeRecord("set_thread_permission_profile", {
            threadId: id,
            profile,
            expectedRevision,
          })
        : save(browserThreads, id, profile, expectedRevision);
    return {
      get: async () => {
        if (isTauri())
          return invokeRecord("get_thread_permission_profile", {
            threadId: id,
          });
        const record = browserThreads.get(id);
        return record ? { record } : inherit();
      },
      set,
      reset: (revision) => set("ask_user", revision),
    };
  };
  return {
    application,
    thread,
    draft(id: string): ApplicationPermissionProfileClient {
      return {
        get: async () => {
          const record = drafts.get(id);
          return record ? { record } : inherit();
        },
        set: (profile, revision) => save(drafts, id, profile, revision),
        reset: (revision) => save(drafts, id, "ask_user", revision),
      };
    },
    async initialize(draftId: string, remoteId: string) {
      const selection = drafts.get(draftId);
      if (!selection) return;
      const client = thread(remoteId);
      const { record } = await client.get();
      if (record.revision === 0) await client.set(selection.profile, 0);
      else if (record.profile !== selection.profile)
        throw { category: "PERMISSION_PROFILE_CONFLICT", retryable: true };
      drafts.delete(draftId);
    },
  };
}
