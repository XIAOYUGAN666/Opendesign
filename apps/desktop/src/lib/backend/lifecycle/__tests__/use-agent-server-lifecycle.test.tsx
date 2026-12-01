import { act, renderHook, waitFor } from "@testing-library/react";

import {
  type AgentServerConnection,
  type AgentServerClientError,
  type AgentServerLifecycleClient,
  type AgentServerLifecycleClientSnapshot,
  type AgentServerLifecycleSnapshot,
} from "@/lib/backend/lifecycle/agent-server-lifecycle";
import { useAgentServerLifecycle } from "@/lib/backend/lifecycle/use-agent-server-lifecycle";

const connection: AgentServerConnection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent",
  uiAccessToken: "agent-ui-access-token",
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

function createFakeClient(
  initialStatus: AgentServerLifecycleSnapshot = { phase: "ready", connection },
) {
  let listener:
    ((snapshot: AgentServerLifecycleClientSnapshot) => void) | undefined;
  const order: string[] = [];
  const unsubscribe = jest.fn();
  const client: AgentServerLifecycleClient = {
    subscribe: jest.fn(async (nextListener) => {
      order.push("subscribe");
      listener = nextListener;
      return unsubscribe;
    }),
    getStatus: jest.fn(async () => {
      order.push("getStatus");
      return initialStatus;
    }),
    retry: jest.fn(async () => {
      order.push("retry");
      return connection;
    }),
  };

  return {
    client,
    emit(snapshot: AgentServerLifecycleClientSnapshot) {
      listener?.(snapshot);
    },
    order,
    unsubscribe,
  };
}

describe("useAgentServerLifecycle", () => {
  test("starts in selectingClient while client selection is unresolved", async () => {
    const selection = deferred<AgentServerLifecycleClient>();
    const fake = createFakeClient();
    const { result } = renderHook(() =>
      useAgentServerLifecycle({
        createClient: () => selection.promise,
      }),
    );

    expect(result.current.state).toEqual({ phase: "selectingClient" });
    selection.resolve(fake.client);
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  });

  test("subscribes before status without starting from a stopped snapshot", async () => {
    const fake = createFakeClient({ phase: "stopped" });
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );

    await waitFor(() => expect(fake.client.getStatus).toHaveBeenCalledTimes(1));
    expect(result.current.state).toEqual({ phase: "booting" });
    expect(fake.order).toEqual(["subscribe", "getStatus"]);
    expect(fake.client.retry).not.toHaveBeenCalled();
  });

  test("workspaces intermediate snapshots and exposes the validated ready connection", async () => {
    const fake = createFakeClient();
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));

    act(() => fake.emit({ phase: "starting" }));
    expect(result.current.state).toEqual({ phase: "startingAgentServer" });
    act(() => fake.emit({ phase: "waitingForReadiness" }));
    expect(result.current.state).toEqual({ phase: "waitingForReadiness" });
    act(() => fake.emit({ phase: "ready", connection }));
    expect(result.current.state).toEqual({ phase: "ready", connection });
  });

  test("workspaces safe failure details", async () => {
    const fake = createFakeClient();
    jest
      .mocked(fake.client.getStatus)
      .mockRejectedValueOnce({ secret: "hidden" });
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );

    await waitFor(() => expect(result.current.state.phase).toBe("failed"));
    expect(result.current.state).toEqual({
      phase: "failed",
      error: {
        category: "contractViolation",
        retryable: true,
      },
    });
  });

  test("deduplicates simultaneous retries", async () => {
    const fake = createFakeClient({
      phase: "failed",
      error: {
        category: "readinessTimeout",
        retryable: true,
      },
    });
    const status = deferred<AgentServerLifecycleSnapshot>();
    jest.mocked(fake.client.getStatus).mockImplementationOnce(async () => {
      throw new Error("initial failure");
    });
    jest
      .mocked(fake.client.getStatus)
      .mockImplementationOnce(() => status.promise);
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("failed"));

    let first!: Promise<void>;
    let second!: Promise<void>;
    act(() => {
      first = result.current.retry();
      second = result.current.retry();
    });
    expect(first).toBe(second);
    status.resolve({ phase: "ready", connection });
    await act(async () => first);
    expect(fake.client.getStatus).toHaveBeenCalledTimes(2);
    expect(fake.client.retry).not.toHaveBeenCalled();
  });

  test("uses the explicit retry command to recover a failed server", async () => {
    const failure: AgentServerLifecycleSnapshot = {
      phase: "failed",
      error: {
        category: "spawnFailed",
        retryable: true,
      },
    };
    const fake = createFakeClient(failure);
    jest.mocked(fake.client.getStatus).mockResolvedValue(failure);
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("failed"));

    await act(async () => result.current.retry());

    expect(fake.client.retry).toHaveBeenCalledTimes(1);
    expect(result.current.state).toEqual({ phase: "ready", connection });
  });

  test("resolves and rejects a pending retry from lifecycle events", async () => {
    const fake = createFakeClient({
      phase: "failed",
      error: {
        category: "spawnFailed",
        retryable: true,
      },
    });
    const status = deferred<AgentServerLifecycleSnapshot>();
    jest.mocked(fake.client.getStatus).mockImplementationOnce(async () => {
      throw new Error("initial failure");
    });
    jest.mocked(fake.client.getStatus).mockImplementation(() => status.promise);
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("failed"));

    let retry!: Promise<void>;
    act(() => {
      retry = result.current.retry();
      fake.emit({ phase: "ready", connection });
    });
    await expect(retry).resolves.toBeUndefined();

    let rejectedRetry!: Promise<void>;
    act(() => {
      rejectedRetry = result.current.retry();
      fake.emit({
        phase: "failed",
        error: {
          category: "serverExited",
          retryable: true,
        },
      });
    });
    await expect(rejectedRetry).rejects.toEqual({
      category: "serverExited",
      retryable: true,
    } satisfies AgentServerClientError);
  });

  test("ignores stale status completion after a newer lifecycle event", async () => {
    const fake = createFakeClient();
    const status = deferred<AgentServerLifecycleSnapshot>();
    jest
      .mocked(fake.client.getStatus)
      .mockImplementationOnce(() => status.promise);
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(fake.client.subscribe).toHaveBeenCalled());
    act(() =>
      fake.emit({
        phase: "failed",
        error: {
          category: "serverExited",
          retryable: true,
        },
      }),
    );
    status.resolve({ phase: "ready", connection });
    await waitFor(() => expect(result.current.state.phase).toBe("failed"));
  });

  test("unsubscribes and rejects a pending retry on unmount without stopping", async () => {
    const fake = createFakeClient({
      phase: "failed",
      error: {
        category: "spawnFailed",
        retryable: true,
      },
    });
    jest.mocked(fake.client.getStatus).mockImplementationOnce(async () => {
      throw new Error("initial failure");
    });
    const status = deferred<AgentServerLifecycleSnapshot>();
    jest.mocked(fake.client.getStatus).mockImplementation(() => status.promise);
    const { result, unmount } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("failed"));
    let retry!: Promise<void>;
    act(() => {
      retry = result.current.retry();
    });
    unmount();

    await expect(retry).rejects.toMatchObject({
      category: "contractViolation",
    });
    expect(fake.unsubscribe).toHaveBeenCalledTimes(1);
  });

  test("turns client selection failure into a retryable serverExited error", async () => {
    const { result } = renderHook(() =>
      useAgentServerLifecycle({
        createClient: async () => {
          throw new Error("selection failed");
        },
      }),
    );

    await waitFor(() => expect(result.current.state.phase).toBe("failed"));
    expect(result.current.state).toEqual({
      phase: "failed",
      error: {
        category: "contractViolation",
        retryable: true,
      },
    });
  });
});
