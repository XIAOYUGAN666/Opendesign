import { invoke, isTauri } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

export * from "./agent-server-contract";
import {
  parseAgentServerConnection,
  parseAgentServerLifecycleSnapshot,
  parseAgentServerPublicError,
  type AgentServerClientError,
  type AgentServerLifecycleClient,
} from "./agent-server-contract";

const LIFECYCLE_EVENT = "agent-server-lifecycle";
function safeLifecycleError(value: unknown): AgentServerClientError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    return Object.freeze({ category: "contractViolation", retryable: true });
  }
}

export function createTauriAgentServerLifecycleClient(): AgentServerLifecycleClient {
  return {
    async retry() {
      try {
        return parseAgentServerConnection(
          await invoke<unknown>("retry_agent_server"),
        );
      } catch (error) {
        throw safeLifecycleError(error);
      }
    },

    async getStatus() {
      try {
        return parseAgentServerLifecycleSnapshot(
          await invoke<unknown>("get_agent_server_status"),
        );
      } catch (error) {
        throw safeLifecycleError(error);
      }
    },

    async subscribe(listener) {
      try {
        return await listen<unknown>(LIFECYCLE_EVENT, (event) => {
          try {
            listener(parseAgentServerLifecycleSnapshot(event.payload));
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

export type E2eAgentServerLifecycleModule = {
  readonly createE2eAgentServerLifecycleClient: (
    agentServerUrl: unknown,
  ) => AgentServerLifecycleClient;
};

export type BrowserAgentServerLifecycleModule = {
  readonly createBrowserAgentServerLifecycleClient: (
    agentServerUrl: unknown,
  ) => AgentServerLifecycleClient;
  readonly createBrowserDevelopmentUnavailableLifecycleClient: () => AgentServerLifecycleClient;
};

export type AgentServerLifecycleSelectionOptions = {
  readonly e2eEnabled: string | undefined;
  readonly e2eAgentServerUrl: unknown;
  readonly browserDevelopmentEnabled?: string;
  readonly browserAgentServerUrl?: unknown;
  readonly nodeEnvironment?: string;
  readonly isTauriRuntime?: () => boolean;
  readonly loadE2eClient?: () => Promise<E2eAgentServerLifecycleModule>;
  readonly loadBrowserClient?: () => Promise<BrowserAgentServerLifecycleModule>;
};

function hasValidE2eConfiguration(
  e2eEnabled: string | undefined,
  e2eAgentServerUrl: unknown,
) {
  if (e2eEnabled !== "1") return false;

  try {
    parseAgentServerConnection({
      agentServerUrl: e2eAgentServerUrl,
      assistantId: "agent",
      uiAccessToken: "e2e-development-access-token",
    });
    return true;
  } catch {
    return false;
  }
}

function hasValidBrowserDevelopmentConfiguration(
  browserDevelopmentEnabled: string | undefined,
  browserAgentServerUrl: unknown,
  nodeEnvironment: string | undefined,
) {
  if (browserDevelopmentEnabled !== "1" || nodeEnvironment !== "development") {
    return false;
  }

  try {
    parseAgentServerConnection({
      agentServerUrl: browserAgentServerUrl,
      assistantId: "agent",
      uiAccessToken: "browser-development-access-token",
    });
    return true;
  } catch {
    return false;
  }
}

/**
 * Selects a lifecycle client without allowing a normal browser page to reach
 * Tauri IPC. Tauri always takes precedence over browser-only test and dev seams.
 */
export async function createAgentServerLifecycleClient({
  e2eEnabled,
  e2eAgentServerUrl,
  browserDevelopmentEnabled,
  browserAgentServerUrl,
  nodeEnvironment = process.env.NODE_ENV,
  isTauriRuntime = isTauri,
  loadE2eClient = () => import("./e2e-agent-server-lifecycle"),
  loadBrowserClient = () => import("./browser-agent-server-lifecycle"),
}: AgentServerLifecycleSelectionOptions): Promise<AgentServerLifecycleClient> {
  if (isTauriRuntime()) {
    return createTauriAgentServerLifecycleClient();
  }

  if (hasValidE2eConfiguration(e2eEnabled, e2eAgentServerUrl)) {
    const { createE2eAgentServerLifecycleClient } = await loadE2eClient();
    return createE2eAgentServerLifecycleClient(e2eAgentServerUrl);
  }

  const {
    createBrowserDevelopmentUnavailableLifecycleClient,
    createBrowserAgentServerLifecycleClient,
  } = await loadBrowserClient();
  if (
    hasValidBrowserDevelopmentConfiguration(
      browserDevelopmentEnabled,
      browserAgentServerUrl,
      nodeEnvironment,
    )
  ) {
    return createBrowserAgentServerLifecycleClient(browserAgentServerUrl);
  }

  return createBrowserDevelopmentUnavailableLifecycleClient();
}
