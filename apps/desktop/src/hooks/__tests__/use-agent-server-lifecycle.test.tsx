import { act, renderHook, waitFor } from "@testing-library/react";

import {
  type AgentServerConnection,
  type AgentServerLifecycleClient,
  type AgentServerLifecycleSnapshot,
  type AgentServerPublicError,
} from "@/lib/agent-server/agent-server-lifecycle";
import { useAgentServerLifecycle } from "@/hooks/use-agent-server-lifecycle";

const connection: AgentServerConnection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent",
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
  let listener: ((snapshot: AgentServerLifecycleSnapshot) => void) | undefined;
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
    start: jest.fn(async () => {
      order.push("start");
      return connection;
    }),
    stop: jest.fn(async () => undefined),
  };

  return {
    client,
    emit(snapshot: AgentServerLifecycleSnapshot) {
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

  test("subscribes before status and starts once from stopped", async () => {
    const fake = createFakeClient({ phase: "stopped" });
    const { result } = renderHook(() =>
      useAgentServerLifecycle({ createClient: async () => fake.client }),
    );

    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    expect(fake.order).toEqual(["subscribe", "getStatus", "start"]);
    expect(fake.client.start).toHaveBeenCalledTimes(1);
  });

  test("projects intermediate snapshots and exposes the validated ready connection", async () => {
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

  test("projects safe failure details", async () => {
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
        category: "serverExited",
        message: "The local Agent Server lifecycle failed.",
        retryable: true,
      },
    });
  });

  test("deduplicates simultaneous retries", async () => {
    const fake = createFakeClient({
      phase: "failed",
      error: {
        category: "readinessTimeout",
        message: "Timed out.",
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
    expect(fake.client.start).not.toHaveBeenCalled();
  });

  test("resolves and rejects a pending retry from lifecycle events", async () => {
    const fake = createFakeClient({
      phase: "failed",
      error: {
        category: "spawnFailed",
        message: "Failed.",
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
          message: "Exited.",
          retryable: true,
        },
      });
    });
    await expect(rejectedRetry).rejects.toEqual({
      category: "serverExited",
      message: "Exited.",
      retryable: true,
    } satisfies AgentServerPublicError);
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
          message: "Exited.",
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
        message: "Failed.",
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

    await expect(retry).rejects.toMatchObject({ category: "serverExited" });
    expect(fake.unsubscribe).toHaveBeenCalledTimes(1);
    expect(fake.client.stop).not.toHaveBeenCalled();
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
        category: "serverExited",
        message: "The local Agent Server lifecycle failed.",
        retryable: true,
      },
    });
  });
});
