import { Client } from "@langchain/langgraph-sdk";

import {
  parseAgentServerConnection,
  type AgentServerClientError,
  type AgentServerConnection,
  type AgentServerLifecycleClient,
  type AgentServerLifecycleSnapshot,
} from "./agent-server-contract";

export const BROWSER_AGENT_SERVER_READINESS_TIMEOUT_MS = 3_000;

type BrowserSdkClient = Pick<Client, "assistants">;

export type BrowserAgentServerLifecycleOptions = {
  readonly client?: BrowserSdkClient;
  readonly fetchImpl?: typeof fetch;
};

const browserDevelopmentUnavailable = Object.freeze({
  category: "browserDevelopmentUnavailable" as const,
  retryable: false as const,
});

const browserAgentServerUnavailable = Object.freeze({
  category: "browserAgentServerUnavailable" as const,
  retryable: true as const,
});

const browserAgentServerUnexpectedResponder = Object.freeze({
  category: "browserAgentServerUnexpectedResponder" as const,
  retryable: true as const,
});

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseBrowserConnection(
  agentServerUrl: unknown,
  uiAccessToken: unknown,
): AgentServerConnection {
  try {
    return parseAgentServerConnection({
      agentServerUrl,
      assistantId: "agent",
      uiAccessToken,
    });
  } catch {
    throw browserDevelopmentUnavailable;
  }
}

function isExpectedHealthResponse(value: unknown) {
  return isRecord(value) && value.ok === true;
}

function isExpectedAssistant(value: unknown) {
  return (
    Array.isArray(value) &&
    value.some(
      (assistant) =>
        isRecord(assistant) &&
        assistant.graph_id === "agent" &&
        assistant.name === "agent",
    )
  );
}

async function probeBrowserAgentServer(
  connection: AgentServerConnection,
  client: BrowserSdkClient,
  fetchImpl: typeof fetch | undefined,
): Promise<AgentServerConnection> {
  if (typeof fetchImpl !== "function") {
    throw browserAgentServerUnavailable;
  }

  const controller = new AbortController();
  const timeout = globalThis.setTimeout(
    () => controller.abort(),
    BROWSER_AGENT_SERVER_READINESS_TIMEOUT_MS,
  );

  try {
    let healthResponse: Response;
    try {
      healthResponse = await fetchImpl(`${connection.agentServerUrl}/ok`, {
        cache: "no-store",
        signal: controller.signal,
      });
    } catch {
      throw browserAgentServerUnavailable;
    }

    if (!healthResponse.ok) {
      throw browserAgentServerUnexpectedResponder;
    }

    let healthPayload: unknown;
    try {
      healthPayload = await healthResponse.json();
    } catch {
      throw browserAgentServerUnexpectedResponder;
    }

    if (!isExpectedHealthResponse(healthPayload)) {
      throw browserAgentServerUnexpectedResponder;
    }

    let assistant: unknown;
    try {
      assistant = await client.assistants.search({
        graphId: "agent",
        limit: 1,
        signal: controller.signal,
      });
    } catch {
      if (controller.signal.aborted) {
        throw browserAgentServerUnavailable;
      }
      throw browserAgentServerUnexpectedResponder;
    }

    if (!isExpectedAssistant(assistant)) {
      throw browserAgentServerUnexpectedResponder;
    }

    return connection;
  } finally {
    globalThis.clearTimeout(timeout);
  }
}

function createUnavailableLifecycleClient(
  error: AgentServerClientError,
): AgentServerLifecycleClient {
  return {
    retry: async () => Promise.reject(error),
    getStatus: async () => Promise.reject(error),
    subscribe: async () => () => undefined,
  };
}

export function createBrowserDevelopmentUnavailableLifecycleClient(): AgentServerLifecycleClient {
  return createUnavailableLifecycleClient(browserDevelopmentUnavailable);
}

export function createBrowserAgentServerLifecycleClient(
  agentServerUrl: unknown,
  uiAccessToken: unknown,
  options: BrowserAgentServerLifecycleOptions = {},
): AgentServerLifecycleClient {
  let connection: AgentServerConnection;
  try {
    connection = parseBrowserConnection(agentServerUrl, uiAccessToken);
  } catch {
    return createUnavailableLifecycleClient(browserDevelopmentUnavailable);
  }

  const client =
    options.client ??
    new Client({
      apiUrl: connection.agentServerUrl,
      apiKey: null,
      timeoutMs: BROWSER_AGENT_SERVER_READINESS_TIMEOUT_MS,
    });
  const fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);

  const probe = () => probeBrowserAgentServer(connection, client, fetchImpl);

  return {
    retry: probe,
    async getStatus(): Promise<AgentServerLifecycleSnapshot> {
      return { phase: "ready", connection: await probe() };
    },
    subscribe: async () => () => undefined,
  };
}
