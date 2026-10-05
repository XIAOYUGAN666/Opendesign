import {
  parseApiServerConnection,
  type ApiServerClientError,
  type ApiServerConnection,
  type ApiServerLifecycleClient,
  type ApiServerLifecycleSnapshot,
} from "./api-server-contract";

export const BROWSER_API_SERVER_READINESS_TIMEOUT_MS = 3_000;

type BrowserApiServerLifecycleOptions = {
  readonly fetchImpl?: typeof fetch;
};

const unavailable = Object.freeze({
  category: "browserApiServerUnavailable" as const,
  retryable: true as const,
});
const unexpectedResponder = Object.freeze({
  category: "browserApiServerUnexpectedResponder" as const,
  retryable: true as const,
});

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function createUnavailableClient(
  error: ApiServerClientError,
): ApiServerLifecycleClient {
  return {
    retry: async () => Promise.reject(error),
    getStatus: async () => Promise.reject(error),
    subscribe: async () => () => undefined,
  };
}

function isExpectedHealthPayload(value: unknown): boolean {
  return isRecord(value) && value.ok === true;
}

export function createBrowserApiServerLifecycleClient(
  apiServerUrl: unknown,
  publicAccessToken: unknown,
  options: BrowserApiServerLifecycleOptions = {},
): ApiServerLifecycleClient {
  let connection: ApiServerConnection;
  try {
    connection = parseApiServerConnection({ apiServerUrl, publicAccessToken });
  } catch {
    return createUnavailableClient(unavailable);
  }

  const fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);

  const probe = async (): Promise<ApiServerConnection> => {
    if (typeof fetchImpl !== "function") throw unavailable;

    const controller = new AbortController();
    const timeout = globalThis.setTimeout(
      () => controller.abort(),
      BROWSER_API_SERVER_READINESS_TIMEOUT_MS,
    );
    try {
      let response: Response;
      try {
        response = await fetchImpl(`${connection.apiServerUrl}/ok`, {
          cache: "no-store",
          headers: { Authorization: `Bearer ${connection.publicAccessToken}` },
          signal: controller.signal,
        });
      } catch {
        throw unavailable;
      }
      if (!response.ok) throw unexpectedResponder;

      let payload: unknown;
      try {
        payload = await response.json();
      } catch {
        throw unexpectedResponder;
      }
      if (!isExpectedHealthPayload(payload)) throw unexpectedResponder;
      return connection;
    } finally {
      globalThis.clearTimeout(timeout);
    }
  };

  const readySnapshot = async (): Promise<ApiServerLifecycleSnapshot> => ({
    phase: "ready",
    connection: await probe(),
  });

  return {
    retry: probe,
    getStatus: readySnapshot,
    subscribe: async () => () => undefined,
  };
}
