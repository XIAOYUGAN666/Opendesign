export type AgentServerConnection = {
  readonly agentServerUrl: string;
  readonly assistantId: "agent";
};

export type AgentServerPublicErrorCategory =
  | "developmentEnvironmentUnavailable"
  | "portAllocationFailed"
  | "spawnFailed"
  | "readinessTimeout"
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

export type AgentServerClientError =
  AgentServerPublicError | AgentServerContractViolation;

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
  start(): Promise<AgentServerConnection>;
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
  "serverExited",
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

export function parseAgentServerConnection(
  value: unknown,
): AgentServerConnection {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["agentServerUrl", "assistantId"]) ||
    !isSafeLoopbackHttpUrl(value.agentServerUrl) ||
    value.assistantId !== "agent"
  ) {
    throw new Error("Invalid Agent Server connection");
  }

  return {
    agentServerUrl: value.agentServerUrl,
    assistantId: "agent",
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
