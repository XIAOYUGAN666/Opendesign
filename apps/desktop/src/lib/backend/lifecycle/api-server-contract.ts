export type ApiServerConnection = {
  readonly apiServerUrl: string;
  readonly publicAccessToken: string;
};

export type ApiServerPublicErrorCategory =
  | "developmentEnvironmentUnavailable"
  | "portAllocationFailed"
  | "spawnFailed"
  | "readinessTimeout"
  | "serverExited";

export type ApiServerPublicError = {
  readonly category: ApiServerPublicErrorCategory;
  readonly retryable: boolean;
};

export type ApiServerContractViolation = {
  readonly category: "contractViolation";
  readonly retryable: true;
};

export type ApiServerBrowserDevelopmentUnavailable = {
  readonly category: "browserDevelopmentUnavailable";
  readonly retryable: false;
};

export type ApiServerBrowserApiServerUnavailable = {
  readonly category: "browserApiServerUnavailable";
  readonly retryable: true;
};

export type ApiServerBrowserApiServerUnexpectedResponder = {
  readonly category: "browserApiServerUnexpectedResponder";
  readonly retryable: true;
};

export type ApiServerBrowserClientError =
  | ApiServerBrowserDevelopmentUnavailable
  | ApiServerBrowserApiServerUnavailable
  | ApiServerBrowserApiServerUnexpectedResponder;

export type ApiServerClientError =
  | ApiServerPublicError
  | ApiServerContractViolation
  | ApiServerBrowserClientError;

export type ApiServerLifecycleSnapshot =
  | { readonly phase: "stopped" }
  | { readonly phase: "starting" }
  | { readonly phase: "waitingForReadiness" }
  | { readonly phase: "ready"; readonly connection: ApiServerConnection }
  | { readonly phase: "failed"; readonly error: ApiServerPublicError };

export type ApiServerLifecycleClientSnapshot =
  | Exclude<ApiServerLifecycleSnapshot, { readonly phase: "failed" }>
  | { readonly phase: "failed"; readonly error: ApiServerClientError };

export type ApiServerLifecycleClient = {
  retry(): Promise<ApiServerConnection>;
  getStatus(): Promise<ApiServerLifecycleSnapshot>;
  subscribe(
    listener: (snapshot: ApiServerLifecycleClientSnapshot) => void,
  ): Promise<() => void>;
};

const ERROR_CATEGORIES: readonly ApiServerPublicErrorCategory[] = [
  "developmentEnvironmentUnavailable",
  "portAllocationFailed",
  "spawnFailed",
  "readinessTimeout",
  "serverExited",
];

const CLIENT_ONLY_ERROR_RETRYABILITY = {
  browserDevelopmentUnavailable: false,
  browserApiServerUnavailable: true,
  browserApiServerUnexpectedResponder: true,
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

function isSafeLoopbackHttpUrl(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const match = /^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})$/u.exec(value);
  return match !== null && Number(match[1]) <= 65_535;
}

function isAccessToken(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{64}$/u.test(value);
}

function isErrorCategory(
  value: unknown,
): value is ApiServerPublicErrorCategory {
  return (
    typeof value === "string" &&
    ERROR_CATEGORIES.some((category) => category === value)
  );
}

function retryableForCategory(category: ApiServerPublicErrorCategory) {
  return category !== "developmentEnvironmentUnavailable";
}

export function parseApiServerConnection(value: unknown): ApiServerConnection {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["apiServerUrl", "publicAccessToken"]) ||
    !isSafeLoopbackHttpUrl(value.apiServerUrl) ||
    !isAccessToken(value.publicAccessToken)
  ) {
    throw new Error("Invalid API Server connection");
  }

  return {
    apiServerUrl: value.apiServerUrl,
    publicAccessToken: value.publicAccessToken,
  };
}

export function parseApiServerPublicError(
  value: unknown,
): ApiServerPublicError {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["category", "retryable"]) ||
    !isErrorCategory(value.category) ||
    typeof value.retryable !== "boolean" ||
    value.retryable !== retryableForCategory(value.category)
  ) {
    throw new Error("Invalid API Server public error");
  }

  return { category: value.category, retryable: value.retryable };
}

export function parseApiServerClientError(
  value: unknown,
): ApiServerClientError {
  try {
    return parseApiServerPublicError(value);
  } catch {
    // Browser-only errors are created by the browser seam, never by Tauri IPC.
  }

  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["category", "retryable"]) ||
    typeof value.category !== "string" ||
    !(value.category in CLIENT_ONLY_ERROR_RETRYABILITY) ||
    typeof value.retryable !== "boolean"
  ) {
    throw new Error("Invalid API Server client error");
  }

  const category =
    value.category as keyof typeof CLIENT_ONLY_ERROR_RETRYABILITY;
  const retryable = CLIENT_ONLY_ERROR_RETRYABILITY[category];
  if (value.retryable !== retryable) {
    throw new Error("Invalid API Server client error");
  }

  return { category, retryable } as ApiServerClientError;
}

export function parseApiServerLifecycleSnapshot(
  value: unknown,
): ApiServerLifecycleSnapshot {
  if (!isRecord(value) || typeof value.phase !== "string") {
    throw new Error("Invalid API Server lifecycle snapshot");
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
        connection: parseApiServerConnection(value.connection),
      };
    } catch {
      throw new Error("Invalid API Server lifecycle snapshot");
    }
  }

  if (value.phase === "failed" && hasExactKeys(value, ["phase", "error"])) {
    try {
      return {
        phase: "failed",
        error: parseApiServerPublicError(value.error),
      };
    } catch {
      throw new Error("Invalid API Server lifecycle snapshot");
    }
  }

  throw new Error("Invalid API Server lifecycle snapshot");
}
