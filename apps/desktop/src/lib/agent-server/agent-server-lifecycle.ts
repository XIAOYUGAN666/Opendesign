import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

export * from "./agent-server-contract";
import {
  parseAgentServerConnection,
  parseAgentServerLifecycleSnapshot,
  parseAgentServerPublicError,
  type AgentServerErrorCategory,
  type AgentServerLifecycleClient,
  type AgentServerPublicError,
} from "./agent-server-contract";

const LIFECYCLE_EVENT = "opendesign://agent-server-lifecycle";
function safeRejectedError(
  value: unknown,
  fallbackCategory: AgentServerErrorCategory,
): AgentServerPublicError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    return {
      category: fallbackCategory,
      message: "The local Agent Server lifecycle returned an invalid response.",
      retryable: true,
    };
  }
}

export function createTauriAgentServerLifecycleClient(): AgentServerLifecycleClient {
  return {
    async start() {
      try {
        return parseAgentServerConnection(
          await invoke<unknown>("start_agent_server"),
        );
      } catch (error) {
        throw safeRejectedError(error, "spawnFailed");
      }
    },

    async getStatus() {
      try {
        return parseAgentServerLifecycleSnapshot(
          await invoke<unknown>("get_agent_server_status"),
        );
      } catch (error) {
        throw safeRejectedError(error, "serverExited");
      }
    },

    async stop() {
      try {
        const response = await invoke<unknown>("stop_agent_server");
        if (response !== null && response !== undefined) {
          throw new Error("Invalid Agent Server stop response");
        }
      } catch (error) {
        throw safeRejectedError(error, "shutdownFailed");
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
              error: {
                category: "serverExited",
                message:
                  "The local Agent Server lifecycle returned an invalid lifecycle event.",
                retryable: true,
              },
            });
          }
        });
      } catch (error) {
        throw safeRejectedError(error, "serverExited");
      }
    },
  };
}

export type E2eAgentServerLifecycleModule = {
  readonly createE2eAgentServerLifecycleClient: (
    agentServerUrl: unknown,
  ) => AgentServerLifecycleClient;
};

export type AgentServerLifecycleSelectionOptions = {
  readonly e2eEnabled: string | undefined;
  readonly e2eAgentServerUrl: unknown;
  readonly loadE2eClient?: () => Promise<E2eAgentServerLifecycleModule>;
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
    });
    return true;
  } catch {
    return false;
  }
}

/** Selects the browser-only E2E seam only for an explicit validated loopback URL. */
export async function createAgentServerLifecycleClient({
  e2eEnabled,
  e2eAgentServerUrl,
  loadE2eClient = () => import("./e2e-agent-server-lifecycle"),
}: AgentServerLifecycleSelectionOptions): Promise<AgentServerLifecycleClient> {
  if (!hasValidE2eConfiguration(e2eEnabled, e2eAgentServerUrl)) {
    return createTauriAgentServerLifecycleClient();
  }

  const { createE2eAgentServerLifecycleClient } = await loadE2eClient();
  return createE2eAgentServerLifecycleClient(e2eAgentServerUrl);
}
