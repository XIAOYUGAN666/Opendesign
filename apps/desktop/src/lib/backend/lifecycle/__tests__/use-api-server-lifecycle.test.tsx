import { act, renderHook, waitFor } from "@testing-library/react";

import {
  type ApiServerConnection,
  type ApiServerLifecycleClient,
  type ApiServerLifecycleSnapshot,
} from "@/lib/backend/lifecycle/api-server-lifecycle";
import { useApiServerLifecycle } from "@/lib/backend/lifecycle/use-api-server-lifecycle";

const connection: ApiServerConnection = {
  apiServerUrl: "http://127.0.0.1:8124",
  publicAccessToken: "c".repeat(64),
};

function createClient(
  initialStatus: ApiServerLifecycleSnapshot = { phase: "ready", connection },
) {
  let listener: ((snapshot: ApiServerLifecycleSnapshot) => void) | undefined;
  const client: ApiServerLifecycleClient = {
    subscribe: jest.fn(async (next) => {
      listener = next;
      return jest.fn();
    }),
    getStatus: jest.fn(async () => initialStatus),
    retry: jest.fn(async () => connection),
  };
  return {
    client,
    emit: (snapshot: ApiServerLifecycleSnapshot) => listener?.(snapshot),
  };
}

describe("useApiServerLifecycle", () => {
  test("subscribes, validates ready state and can explicitly retry", async () => {
    const fake = createClient({
      phase: "failed",
      error: { category: "spawnFailed", retryable: true },
    });
    const { result } = renderHook(() =>
      useApiServerLifecycle({ createClient: async () => fake.client }),
    );

    await waitFor(() => expect(result.current.state.phase).toBe("failed"));
    await act(async () => result.current.retry());
    expect(fake.client.retry).toHaveBeenCalledTimes(1);
    expect(result.current.state).toEqual({ phase: "ready", connection });
  });

  test("workspaces lifecycle events and hides malformed errors", async () => {
    const fake = createClient();
    const { result } = renderHook(() =>
      useApiServerLifecycle({ createClient: async () => fake.client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));

    act(() => fake.emit({ phase: "waitingForReadiness" }));
    expect(result.current.state).toEqual({ phase: "waitingForReadiness" });
    act(() =>
      fake.emit({
        phase: "failed",
        error: { category: "contractViolation", retryable: true } as never,
      }),
    );
    expect(result.current.state).toEqual({
      phase: "failed",
      error: { category: "contractViolation", retryable: true },
    });
  });

  test("does not let a stale initial status overwrite a newer lifecycle event", async () => {
    let listener: ((snapshot: ApiServerLifecycleSnapshot) => void) | undefined;
    let resolveStatus:
      ((snapshot: ApiServerLifecycleSnapshot) => void) | undefined;
    const status = new Promise<ApiServerLifecycleSnapshot>((resolve) => {
      resolveStatus = resolve;
    });
    const client: ApiServerLifecycleClient = {
      subscribe: jest.fn(async (next) => {
        listener = next;
        return jest.fn();
      }),
      getStatus: jest.fn(() => status),
      retry: jest.fn(async () => connection),
    };
    const { result } = renderHook(() =>
      useApiServerLifecycle({ createClient: async () => client }),
    );

    await waitFor(() => expect(client.getStatus).toHaveBeenCalledTimes(1));
    act(() => listener?.({ phase: "ready", connection }));
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));

    await act(async () => {
      resolveStatus?.({ phase: "waitingForReadiness" });
      await status;
    });
    expect(result.current.state).toEqual({ phase: "ready", connection });
  });

  test("reconciles a nonterminal startup snapshot when the ready event was missed", async () => {
    const client: ApiServerLifecycleClient = {
      subscribe: jest.fn(async () => jest.fn()),
      getStatus: jest
        .fn()
        .mockResolvedValueOnce({ phase: "waitingForReadiness" })
        .mockResolvedValueOnce({ phase: "ready", connection }),
      retry: jest.fn(async () => connection),
    };
    const { result } = renderHook(() =>
      useApiServerLifecycle({ createClient: async () => client }),
    );

    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    expect(client.getStatus).toHaveBeenCalledTimes(2);
  });

  test("joins an in-flight API startup before completing an explicit retry", async () => {
    const fake = createClient({ phase: "waitingForReadiness" });
    const { result } = renderHook(() =>
      useApiServerLifecycle({ createClient: () => fake.client }),
    );
    await waitFor(() =>
      expect(result.current.state.phase).toBe("waitingForReadiness"),
    );

    await act(async () => result.current.retry());

    expect(fake.client.retry).toHaveBeenCalledTimes(1);
    expect(result.current.state).toEqual({ phase: "ready", connection });
  });
});
