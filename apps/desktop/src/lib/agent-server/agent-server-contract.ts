export type AgentServerConnection = {
  readonly agentServerUrl: string;
  readonly assistantId: "agent";
  readonly uiAccessToken: string;
};

export type AgentServerPublicErrorCategory =
  | "developmentEnvironmentUnavailable"
  | "portAllocationFailed"
  | "spawnFailed"
  | "readinessTimeout"
  | "runtimeReconciliationFailed"
  | "serverExited";

export type AgentServerErrorCategory = AgentServerPublicErrorCategory;

export type AgentServerPublicError = {
  readonly category: AgentServerPublicErrorCategory;
  readonly retryable: boolean;
};

export type AgentServerContractViolation = {
  readonly category: "contractViolation";
  readonly retryable: true;
};

export type AgentServerBrowserDevelopmentUnavailable = {
  readonly category: "browserDevelopmentUnavailable";
  readonly retryable: false;
};

export type AgentServerBrowserAgentServerUnavailable = {
  readonly category: "browserAgentServerUnavailable";
  readonly retryable: true;
};

export type AgentServerBrowserAgentServerUnexpectedResponder = {
  readonly category: "browserAgentServerUnexpectedResponder";
  readonly retryable: true;
};

export type AgentServerBrowserClientError =
  | AgentServerBrowserDevelopmentUnavailable
  | AgentServerBrowserAgentServerUnavailable
  | AgentServerBrowserAgentServerUnexpectedResponder;

export type AgentServerClientError =
  | AgentServerPublicError
  | AgentServerContractViolation
  | AgentServerBrowserClientError;

export type AgentServerLifecycleSnapshot =
  | { readonly phase: "stopped" }
  | { readonly phase: "starting" }
  | { readonly phase: "waitingForReadiness" }
  | { readonly phase: "ready"; readonly connection: AgentServerConnection }
  | { readonly phase: "failed"; readonly error: AgentServerPublicError };

export type AgentServerLifecycleClientSnapshot =
  | Exclude<AgentServerLifecycleSnapshot, { readonly phase: "failed" }>
  | { readonly phase: "failed"; readonly error: AgentServerClientError };

export type AgentServerLifecycleClient = {
  retry(): Promise<AgentServerConnection>;
  getStatus(): Promise<AgentServerLifecycleSnapshot>;
  subscribe(
    listener: (snapshot: AgentServerLifecycleClientSnapshot) => void,
  ): Promise<() => void>;
};

const ERROR_CATEGORIES: readonly AgentServerPublicErrorCategory[] = [
  "developmentEnvironmentUnavailable",
  "portAllocationFailed",
  "spawnFailed",
  "readinessTimeout",
  "runtimeReconciliationFailed",
  "serverExited",
];

const CLIENT_ONLY_ERROR_RETRYABILITY = {
  contractViolation: true,
  browserDevelopmentUnavailable: false,
  browserAgentServerUnavailable: true,
  browserAgentServerUnexpectedResponder: true,
} as const;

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

function isErrorCategory(
  value: unknown,
): value is AgentServerPublicErrorCategory {
  return (
    typeof value === "string" &&
    ERROR_CATEGORIES.some((category) => category === value)
  );
}

function retryableForCategory(category: AgentServerPublicErrorCategory) {
  return category !== "developmentEnvironmentUnavailable";
}

function isSafeLoopbackHttpUrl(value: unknown): value is string {
  if (typeof value !== "string") {
    return false;
  }

  const match = /^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})$/.exec(value);
  return match !== null && Number(match[1]) <= 65_535;
}

function isAccessToken(value: unknown): value is string {
  return typeof value === "string" && /^[A-Za-z0-9._~-]{16,256}$/u.test(value);
}

export function parseAgentServerConnection(
  value: unknown,
): AgentServerConnection {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["agentServerUrl", "assistantId", "uiAccessToken"]) ||
    !isSafeLoopbackHttpUrl(value.agentServerUrl) ||
    value.assistantId !== "agent" ||
    !isAccessToken(value.uiAccessToken)
  ) {
    throw new Error("Invalid Agent Server connection");
  }

  return {
    agentServerUrl: value.agentServerUrl,
    assistantId: "agent",
    uiAccessToken: value.uiAccessToken,
  };
}

export function parseAgentServerPublicError(
  value: unknown,
): AgentServerPublicError {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["category", "retryable"]) ||
    !isErrorCategory(value.category) ||
    typeof value.retryable !== "boolean" ||
    value.retryable !== retryableForCategory(value.category)
  ) {
    throw new Error("Invalid Agent Server public error");
  }

  return {
    category: value.category,
    retryable: value.retryable,
  };
}

export function parseAgentServerClientError(
  value: unknown,
): AgentServerClientError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    // Browser-only errors deliberately remain outside the Tauri IPC DTO parser.
  }

  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["category", "retryable"]) ||
    typeof value.category !== "string" ||
    !(value.category in CLIENT_ONLY_ERROR_RETRYABILITY) ||
    typeof value.retryable !== "boolean"
  ) {
    throw new Error("Invalid Agent Server client error");
  }

  const category =
    value.category as keyof typeof CLIENT_ONLY_ERROR_RETRYABILITY;
  const retryable = CLIENT_ONLY_ERROR_RETRYABILITY[category];
  if (value.retryable !== retryable) {
    throw new Error("Invalid Agent Server client error");
  }

  return { category, retryable } as AgentServerClientError;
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
