import type { Client } from "@langchain/langgraph-sdk";

jest.mock("@langchain/langgraph-sdk", () => ({ Client: jest.fn() }));

import {
  BROWSER_AGENT_SERVER_READINESS_TIMEOUT_MS,
  createBrowserAgentServerLifecycleClient,
} from "@/lib/backend/lifecycle/browser-agent-server-lifecycle";

type BrowserSdkClient = Pick<Client, "assistants">;
const uiAccessToken = "browser-test-access-token";

function healthyFetch() {
  return jest.fn(async () => ({
    ok: true,
    json: async () => ({ ok: true }),
  })) as unknown as typeof fetch;
}

function createSdkClient(
  assistant: {
    readonly assistant_id: string;
    readonly graph_id: string;
    readonly name: string;
  } = {
    assistant_id: "generated-assistant-id",
    graph_id: "agent",
    name: "agent",
  },
) {
  return {
    assistants: {
      search: jest.fn(async () => [assistant]),
    },
  } as unknown as BrowserSdkClient;
}

describe("browser Agent Server lifecycle client", () => {
  afterEach(() => {
    jest.useRealTimers();
  });

  test("returns a ready connection only after health and the expected assistant respond", async () => {
    const fetchImpl = healthyFetch();
    const client = createSdkClient();
    const lifecycle = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      { client, fetchImpl },
    );

    await expect(lifecycle.getStatus()).resolves.toEqual({
      phase: "ready",
      connection: {
        agentServerUrl: "http://127.0.0.1:2024",
        assistantId: "agent",
        uiAccessToken,
      },
    });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/ok",
      expect.objectContaining({ cache: "no-store" }),
    );
    expect(client.assistants.search).toHaveBeenCalledWith(
      expect.objectContaining({
        graphId: "agent",
        limit: 1,
        signal: expect.any(AbortSignal),
      }),
    );
  });

  test("classifies an unavailable loopback server without exposing the transport error", async () => {
    const lifecycle = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      {
        client: createSdkClient(),
        fetchImpl: jest.fn(async () => {
          throw new Error("ECONNREFUSED 127.0.0.1:2024");
        }) as unknown as typeof fetch,
      },
    );

    await expect(lifecycle.getStatus()).rejects.toEqual({
      category: "browserAgentServerUnavailable",
      retryable: true,
    });
  });

  test("rejects an unexpected health payload or assistant identity", async () => {
    const invalidHealth = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      {
        client: createSdkClient(),
        fetchImpl: jest.fn(async () => ({
          ok: true,
          json: async () => ({ ok: false }),
        })) as unknown as typeof fetch,
      },
    );
    const wrongAssistant = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      {
        client: createSdkClient({
          assistant_id: "generated-assistant-id",
          graph_id: "other",
          name: "agent",
        }),
        fetchImpl: healthyFetch(),
      },
    );

    await expect(invalidHealth.getStatus()).rejects.toEqual({
      category: "browserAgentServerUnexpectedResponder",
      retryable: true,
    });
    await expect(wrongAssistant.retry()).rejects.toEqual({
      category: "browserAgentServerUnexpectedResponder",
      retryable: true,
    });
  });

  test("times out a readiness probe after the fixed three-second budget", async () => {
    jest.useFakeTimers();
    const fetchImpl = jest.fn(
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Timed out", "AbortError"));
          });
        }),
    ) as unknown as typeof fetch;
    const lifecycle = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      { client: createSdkClient(), fetchImpl },
    );

    const status = lifecycle.getStatus();
    const rejection = expect(status).rejects.toEqual({
      category: "browserAgentServerUnavailable",
      retryable: true,
    });
    await jest.advanceTimersByTimeAsync(
      BROWSER_AGENT_SERVER_READINESS_TIMEOUT_MS,
    );

    await rejection;
  });

  test("shares the fixed timeout budget with the assistant query", async () => {
    jest.useFakeTimers();
    const client = {
      assistants: {
        search: jest.fn(
          (query: { readonly signal?: AbortSignal }) =>
            new Promise((_, reject) => {
              query.signal?.addEventListener("abort", () => {
                reject(new DOMException("Timed out", "AbortError"));
              });
            }),
        ),
      },
    } as unknown as BrowserSdkClient;
    const lifecycle = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      { client, fetchImpl: healthyFetch() },
    );

    const status = lifecycle.getStatus();
    const rejection = expect(status).rejects.toEqual({
      category: "browserAgentServerUnavailable",
      retryable: true,
    });
    await jest.advanceTimersByTimeAsync(
      BROWSER_AGENT_SERVER_READINESS_TIMEOUT_MS,
    );

    await rejection;
  });

  test("does not expose process control or emit synthetic lifecycle events", async () => {
    const lifecycle = createBrowserAgentServerLifecycleClient(
      "http://127.0.0.1:2024",
      uiAccessToken,
      { client: createSdkClient(), fetchImpl: healthyFetch() },
    );
    const listener = jest.fn();
    const unsubscribe = await lifecycle.subscribe(listener);

    expect(listener).not.toHaveBeenCalled();
    expect("stop" in lifecycle).toBe(false);
    unsubscribe();
  });
});
