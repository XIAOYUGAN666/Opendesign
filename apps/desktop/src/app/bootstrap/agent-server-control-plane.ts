import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

export type AgentServerConnection = {
  readonly agentServerUrl: string;
  readonly assistantId: string;
};

export type AgentServerErrorCategory =
  | "invalidLauncherConfig"
  | "spawnFailed"
  | "readinessTimeout"
  | "serverExited"
  | "shutdownFailed";

export type AgentServerPublicError = {
  readonly category: AgentServerErrorCategory;
  readonly message: string;
  readonly retryable: boolean;
};

export type AgentServerLifecycleSnapshot =
  | { readonly phase: "stopped" }
  | { readonly phase: "starting" }
  | { readonly phase: "waitingForReadiness" }
  | { readonly phase: "ready"; readonly connection: AgentServerConnection }
  | { readonly phase: "failed"; readonly error: AgentServerPublicError };

export type AgentServerControlPlane = {
  start(): Promise<AgentServerConnection>;
  getStatus(): Promise<AgentServerLifecycleSnapshot>;
  stop(): Promise<void>;
  subscribe(
    listener: (snapshot: AgentServerLifecycleSnapshot) => void,
  ): Promise<() => void>;
};

const LIFECYCLE_EVENT = "opendesign://agent-server-lifecycle";
const ASSISTANT_ID_PATTERN = /^[A-Za-z0-9_-]{1,128}$/;
const LOOPBACK_HTTP_URL_PATTERN =
  /^http:\/\/(?:127\.0\.0\.1|localhost):([1-9][0-9]{0,4})$/;
const ERROR_CATEGORIES = [
  "invalidLauncherConfig",
  "spawnFailed",
  "readinessTimeout",
  "serverExited",
  "shutdownFailed",
] as const;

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

function isErrorCategory(value: unknown): value is AgentServerErrorCategory {
  return (
    typeof value === "string" &&
    ERROR_CATEGORIES.some((category) => category === value)
  );
}

function isSafeLoopbackHttpUrl(value: unknown): value is string {
  if (typeof value !== "string") {
    return false;
  }

  const match = LOOPBACK_HTTP_URL_PATTERN.exec(value);
  return match !== null && Number(match[1]) <= 65_535;
}

function isSafePublicMessage(value: unknown): value is string {
  if (typeof value !== "string" || value.length === 0 || value.length > 512) {
    return false;
  }

  for (let index = 0; index < value.length; index += 1) {
    const codeUnit = value.charCodeAt(index);
    if (codeUnit <= 0x1f || codeUnit === 0x7f) {
      return false;
    }
  }

  return true;
}

export function parseAgentServerConnection(
  value: unknown,
): AgentServerConnection {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["agentServerUrl", "assistantId"]) ||
    !isSafeLoopbackHttpUrl(value.agentServerUrl) ||
    typeof value.assistantId !== "string" ||
    !ASSISTANT_ID_PATTERN.test(value.assistantId)
  ) {
    throw new Error("Invalid Agent Server connection");
  }

  return {
    agentServerUrl: value.agentServerUrl,
    assistantId: value.assistantId,
  };
}

export function parseAgentServerPublicError(
  value: unknown,
): AgentServerPublicError {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["category", "message", "retryable"]) ||
    !isErrorCategory(value.category) ||
    !isSafePublicMessage(value.message) ||
    typeof value.retryable !== "boolean"
  ) {
    throw new Error("Invalid Agent Server public error");
  }

  return {
    category: value.category,
    message: value.message,
    retryable: value.retryable,
  };
}

export function parseAgentServerLifecycleSnapshot(
  value: unknown,
): AgentServerLifecycleSnapshot {
  if (!isRecord(value) || typeof value.phase !== "string") {
    throw new Error("Invalid Agent Server lifecycle snapshot");
  }

  if (
    (value.phase === "stopped" ||
      value.phase === "starting" ||
      value.phase === "waitingForReadiness") &&
    hasExactKeys(value, ["phase"])
  ) {
    return { phase: value.phase };
  }

  if (value.phase === "ready" && hasExactKeys(value, ["phase", "connection"])) {
    try {
      return {
        phase: "ready",
        connection: parseAgentServerConnection(value.connection),
      };
    } catch {
      throw new Error("Invalid Agent Server lifecycle snapshot");
    }
  }

  if (value.phase === "failed" && hasExactKeys(value, ["phase", "error"])) {
    try {
      return {
        phase: "failed",
        error: parseAgentServerPublicError(value.error),
      };
    } catch {
      throw new Error("Invalid Agent Server lifecycle snapshot");
    }
  }

  throw new Error("Invalid Agent Server lifecycle snapshot");
}

function safeRejectedError(
  value: unknown,
  fallbackCategory: AgentServerErrorCategory,
): AgentServerPublicError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    return {
      category: fallbackCategory,
      message:
        "The local Agent Server control plane returned an invalid response.",
      retryable: true,
    };
  }
}

export function createTauriAgentServerControlPlane(): AgentServerControlPlane {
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
                  "The local Agent Server control plane returned an invalid lifecycle event.",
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
