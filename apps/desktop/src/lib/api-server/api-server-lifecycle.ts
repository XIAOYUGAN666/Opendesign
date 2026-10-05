import { invoke, isTauri } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

export * from "./api-server-contract";
export * from "./browser-api-server-lifecycle";
import { createBrowserApiServerLifecycleClient } from "./browser-api-server-lifecycle";
import {
  parseApiServerConnection,
  parseApiServerLifecycleSnapshot,
  parseApiServerPublicError,
  type ApiServerClientError,
  type ApiServerLifecycleClient,
} from "./api-server-contract";

const LIFECYCLE_EVENT = "api-server-lifecycle";

const browserDevelopmentUnavailable = Object.freeze({
  category: "browserDevelopmentUnavailable" as const,
  retryable: false as const,
});

function safeLifecycleError(value: unknown): ApiServerClientError {
  try {
    return parseApiServerPublicError(value);
  } catch {
    return Object.freeze({ category: "contractViolation", retryable: true });
  }
}

export function createTauriApiServerLifecycleClient(): ApiServerLifecycleClient {
  return {
    async retry() {
      try {
        return parseApiServerConnection(
          await invoke<unknown>("retry_api_server"),
        );
      } catch (error) {
        throw safeLifecycleError(error);
      }
    },

    async getStatus() {
      try {
        return parseApiServerLifecycleSnapshot(
          await invoke<unknown>("get_api_server_status"),
        );
      } catch (error) {
        throw safeLifecycleError(error);
      }
    },

    async subscribe(listener) {
      try {
        return await listen<unknown>(LIFECYCLE_EVENT, (event) => {
          try {
            listener(parseApiServerLifecycleSnapshot(event.payload));
          } catch {
            listener({
              phase: "failed",
              error: Object.freeze({
                category: "contractViolation",
                retryable: true,
              }),
            });
          }
        });
      } catch (error) {
        throw safeLifecycleError(error);
      }
    },
  };
}

export function createBrowserDevelopmentUnavailableApiServerLifecycleClient(): ApiServerLifecycleClient {
  return {
    retry: async () => Promise.reject(browserDevelopmentUnavailable),
    getStatus: async () => Promise.reject(browserDevelopmentUnavailable),
    subscribe: async () => () => undefined,
  };
}

export type ApiServerLifecycleSelectionOptions = {
  readonly isTauriRuntime?: () => boolean;
  readonly e2eEnabled?: string;
  readonly e2eApiServerUrl?: unknown;
  readonly e2eApiPublicToken?: unknown;
  readonly browserDevelopmentEnabled?: string;
  readonly browserApiServerUrl?: unknown;
  readonly browserApiPublicToken?: unknown;
  readonly nodeEnvironment?: string;
};

export function createApiServerLifecycleClient({
  isTauriRuntime = isTauri,
  e2eEnabled,
  e2eApiServerUrl,
  e2eApiPublicToken,
  browserDevelopmentEnabled,
  browserApiServerUrl,
  browserApiPublicToken,
  nodeEnvironment = process.env.NODE_ENV,
}: ApiServerLifecycleSelectionOptions = {}): ApiServerLifecycleClient {
  if (isTauriRuntime()) return createTauriApiServerLifecycleClient();

  const hasE2eFixture =
    e2eEnabled === "1" &&
    typeof e2eApiServerUrl === "string" &&
    typeof e2eApiPublicToken === "string";
  if (hasE2eFixture) {
    return createBrowserApiServerLifecycleClient(
      e2eApiServerUrl,
      e2eApiPublicToken,
    );
  }

  const hasBrowserFixture =
    browserDevelopmentEnabled === "1" &&
    nodeEnvironment === "development" &&
    typeof browserApiServerUrl === "string" &&
    typeof browserApiPublicToken === "string";
  if (hasBrowserFixture) {
    return createBrowserApiServerLifecycleClient(
      browserApiServerUrl,
      browserApiPublicToken,
    );
  }

  return createBrowserDevelopmentUnavailableApiServerLifecycleClient();
}
