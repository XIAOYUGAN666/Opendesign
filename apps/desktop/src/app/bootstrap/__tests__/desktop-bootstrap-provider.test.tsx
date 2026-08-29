import { act, render, screen, waitFor } from "@testing-library/react";
import { StrictMode, useEffect } from "react";
import { beforeEach, describe, expect, test, vi } from "vitest";

import type {
  AgentServerConnection,
  AgentServerControlPlane,
  AgentServerLifecycleSnapshot,
  AgentServerPublicError,
} from "@/app/bootstrap/agent-server-control-plane";
import { useDesktopBootstrap } from "@/app/bootstrap/desktop-bootstrap-context";
import { DesktopBootstrapProvider } from "@/app/bootstrap/desktop-bootstrap-provider";

const connection: AgentServerConnection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
};

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

type FakeOptions = {
  readonly subscribe?: ReturnType<typeof deferred<() => void>>;
  readonly status?: AgentServerLifecycleSnapshot;
  readonly statusPromise?: Promise<AgentServerLifecycleSnapshot>;
  readonly startPromise?: Promise<AgentServerConnection>;
};

function createFakeControlPlane(options: FakeOptions = {}) {
  let listener: ((snapshot: AgentServerLifecycleSnapshot) => void) | undefined;
  const order: string[] = [];
  const unsubscribe = vi.fn();
  const controlPlane: AgentServerControlPlane = {
    subscribe: vi.fn(async (nextListener) => {
      order.push("subscribe");
      listener = nextListener;
      if (options.subscribe) {
        return options.subscribe.promise;
      }
      return unsubscribe;
    }),
    getStatus: vi.fn(async () => {
      order.push("getStatus");
      if (options.statusPromise) {
        return options.statusPromise;
      }
      const status: AgentServerLifecycleSnapshot = options.status ?? {
        phase: "stopped",
      };
      return status;
    }),
    start: vi.fn(async () => {
      order.push("start");
      return options.startPromise ? options.startPromise : connection;
    }),
    stop: vi.fn(async () => {
      order.push("stop");
    }),
  };

  return {
    controlPlane,
    emit(snapshot: AgentServerLifecycleSnapshot) {
      listener?.(snapshot);
    },
    order,
    unsubscribe,
  };
}

function Probe({
  onRetry,
}: {
  readonly onRetry?: (retry: () => Promise<void>) => void;
}) {
  const value = useDesktopBootstrap();

  useEffect(() => {
    onRetry?.(value.retry);
  }, [onRetry, value.retry]);

  return <output aria-label="bootstrap-state">{JSON.stringify(value)}</output>;
}

function readValue() {
  return JSON.parse(
    screen.getByLabelText("bootstrap-state").textContent ?? "",
  ) as {
    state: { phase: string; error?: AgentServerPublicError };
    lastReadyConnection?: AgentServerConnection;
  };
}

describe("DesktopBootstrapProvider", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  test("subscribes before authoritative status and starts only after a stopped snapshot", async () => {
    const subscription = deferred<() => void>();
    const fake = createFakeControlPlane({ subscribe: subscription });

    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );

    expect(readValue().state.phase).toBe("booting");
    expect(fake.order).toEqual(["subscribe"]);

    await act(async () => subscription.resolve(fake.unsubscribe));

    await waitFor(() => expect(readValue().state.phase).toBe("ready"));
    expect(fake.order).toEqual(["subscribe", "getStatus", "start"]);
  });

  test("projects lifecycle events through the app-owned union", async () => {
    const pendingStart = deferred<AgentServerConnection>();
    const fake = createFakeControlPlane({ startPromise: pendingStart.promise });
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );

    await waitFor(() =>
      expect(readValue().state.phase).toBe("startingAgentServer"),
    );
    act(() => fake.emit({ phase: "waitingForReadiness" }));
    expect(readValue().state.phase).toBe("waitingForReadiness");
    act(() => fake.emit({ phase: "ready", connection }));

    expect(readValue()).toEqual({
      state: { phase: "ready", connection },
      lastReadyConnection: connection,
    });
  });

  test.each([
    ["invalidLauncherConfig", false],
    ["spawnFailed", true],
    ["readinessTimeout", true],
    ["serverExited", true],
    ["shutdownFailed", true],
  ] as const)("exposes the safe %s failure", async (category, retryable) => {
    const error: AgentServerPublicError = {
      category,
      message: `Safe ${category} message.`,
      retryable,
    };
    const fake = createFakeControlPlane({
      status: { phase: "failed", error },
    });
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );

    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    expect(readValue().state.error).toEqual(error);
    expect(fake.controlPlane.start).not.toHaveBeenCalled();
  });

  test("projects a typed spawn rejection into the failed bootstrap state", async () => {
    const error: AgentServerPublicError = {
      category: "spawnFailed",
      message: "The local Agent Server could not be started.",
      retryable: true,
    };
    const fake = createFakeControlPlane({
      startPromise: Promise.reject(error),
    });
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );

    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    expect(readValue().state.error).toEqual(error);
  });

  test("retains only the last safe connection across a later failure", async () => {
    const fake = createFakeControlPlane({
      status: { phase: "ready", connection },
    });
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("ready"));

    act(() =>
      fake.emit({
        phase: "failed",
        error: {
          category: "serverExited",
          message: "The local Agent Server exited.",
          retryable: true,
        },
      }),
    );

    expect(readValue()).toEqual({
      state: {
        phase: "failed",
        error: {
          category: "serverExited",
          message: "The local Agent Server exited.",
          retryable: true,
        },
      },
      lastReadyConnection: connection,
    });
  });

  test("retry queries first and does not start when the server is already ready", async () => {
    const fake = createFakeControlPlane({
      status: { phase: "ready", connection },
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(retry).toBeDefined());
    await waitFor(() => expect(readValue().state.phase).toBe("ready"));
    vi.mocked(fake.controlPlane.getStatus).mockClear();
    vi.mocked(fake.controlPlane.start).mockClear();
    fake.order.length = 0;

    await act(async () => retry?.());

    expect(fake.order).toEqual(["getStatus"]);
    expect(fake.controlPlane.start).not.toHaveBeenCalled();
  });

  test("retry starts after a non-ready authoritative status and resolves after readiness", async () => {
    const fake = createFakeControlPlane({
      status: {
        phase: "failed",
        error: {
          category: "readinessTimeout",
          message: "The local Agent Server timed out.",
          retryable: true,
        },
      },
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    fake.order.length = 0;
    vi.mocked(fake.controlPlane.getStatus).mockImplementation(async () => {
      fake.order.push("getStatus");
      return { phase: "stopped" };
    });

    await act(async () => retry?.());

    expect(fake.order).toEqual(["getStatus", "start"]);
    expect(readValue().state.phase).toBe("ready");
  });

  test("retry joins an in-flight Tauri start and waits for its ready connection", async () => {
    const fake = createFakeControlPlane({
      status: {
        phase: "failed",
        error: {
          category: "readinessTimeout",
          message: "The local Agent Server timed out.",
          retryable: true,
        },
      },
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    fake.order.length = 0;
    vi.mocked(fake.controlPlane.getStatus).mockImplementation(async () => {
      fake.order.push("getStatus");
      return { phase: "waitingForReadiness" };
    });

    await act(async () => retry?.());

    expect(fake.order).toEqual(["getStatus", "start"]);
    expect(readValue().state.phase).toBe("ready");
  });

  test.each(["starting", "waitingForReadiness"] as const)(
    "retry keeps its pending status query authoritative across a %s event",
    async (phase) => {
      const pendingStatus = deferred<AgentServerLifecycleSnapshot>();
      const pendingStart = deferred<AgentServerConnection>();
      const fake = createFakeControlPlane({
        status: {
          phase: "failed",
          error: {
            category: "readinessTimeout",
            message: "The local Agent Server timed out.",
            retryable: true,
          },
        },
        startPromise: pendingStart.promise,
      });
      let retry: (() => Promise<void>) | undefined;
      render(
        <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
          <Probe onRetry={(value) => (retry = value)} />
        </DesktopBootstrapProvider>,
      );
      await waitFor(() => expect(readValue().state.phase).toBe("failed"));
      fake.order.length = 0;
      vi.mocked(fake.controlPlane.getStatus).mockImplementation(async () => {
        fake.order.push("getStatus");
        return pendingStatus.promise;
      });

      let retrySettled = false;
      let retryPromise!: Promise<void>;
      act(() => {
        retryPromise = retry?.() ?? Promise.reject(new Error("missing retry"));
        void retryPromise.then(
          () => {
            retrySettled = true;
          },
          () => {
            retrySettled = true;
          },
        );
      });
      await waitFor(() => expect(fake.order).toEqual(["getStatus"]));
      act(() => fake.emit({ phase }));
      expect(readValue().state.phase).toBe(
        phase === "starting" ? "startingAgentServer" : "waitingForReadiness",
      );

      await act(async () => pendingStatus.resolve({ phase }));
      await waitFor(() => expect(fake.order).toEqual(["getStatus", "start"]));
      expect(retrySettled).toBe(false);

      await act(async () => pendingStart.resolve(connection));
      await expect(retryPromise).resolves.toBeUndefined();
      expect(readValue().state.phase).toBe("ready");
    },
  );

  test("a terminal failure event rejects retry before a stale start completes", async () => {
    const pendingStart = deferred<AgentServerConnection>();
    const fake = createFakeControlPlane({
      status: {
        phase: "failed",
        error: {
          category: "readinessTimeout",
          message: "The local Agent Server timed out.",
          retryable: true,
        },
      },
      startPromise: pendingStart.promise,
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    vi.mocked(fake.controlPlane.getStatus).mockResolvedValue({
      phase: "waitingForReadiness",
    });

    let retryPromise!: Promise<void>;
    act(() => {
      retryPromise = retry?.() ?? Promise.reject(new Error("missing retry"));
    });
    await waitFor(() => expect(fake.controlPlane.start).toHaveBeenCalled());
    const terminalError: AgentServerPublicError = {
      category: "serverExited",
      message: "The local Agent Server exited.",
      retryable: true,
    };
    const rejected = expect(retryPromise).rejects.toEqual(terminalError);

    act(() => fake.emit({ phase: "failed", error: terminalError }));
    await rejected;
    await act(async () =>
      pendingStart.resolve({
        agentServerUrl: "http://localhost:3030",
        assistantId: "stale-agent",
      }),
    );

    expect(readValue()).toEqual({
      state: { phase: "failed", error: terminalError },
    });
  });

  test("a terminal ready event resolves retry before a stale start completes", async () => {
    const pendingStart = deferred<AgentServerConnection>();
    const fake = createFakeControlPlane({
      status: {
        phase: "failed",
        error: {
          category: "readinessTimeout",
          message: "The local Agent Server timed out.",
          retryable: true,
        },
      },
      startPromise: pendingStart.promise,
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    vi.mocked(fake.controlPlane.getStatus).mockResolvedValue({
      phase: "starting",
    });

    let retryPromise!: Promise<void>;
    act(() => {
      retryPromise = retry?.() ?? Promise.reject(new Error("missing retry"));
    });
    await waitFor(() => expect(fake.controlPlane.start).toHaveBeenCalled());
    act(() => fake.emit({ phase: "ready", connection }));

    await expect(retryPromise).resolves.toBeUndefined();
    await act(async () =>
      pendingStart.resolve({
        agentServerUrl: "http://localhost:3030",
        assistantId: "stale-agent",
      }),
    );
    expect(readValue()).toEqual({
      state: { phase: "ready", connection },
      lastReadyConnection: connection,
    });
  });

  test("a typed shared-start rejection rejects retry and exposes the safe failure", async () => {
    const fake = createFakeControlPlane({
      status: {
        phase: "failed",
        error: {
          category: "readinessTimeout",
          message: "The local Agent Server timed out.",
          retryable: true,
        },
      },
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    const startError: AgentServerPublicError = {
      category: "spawnFailed",
      message: "The local Agent Server could not be started.",
      retryable: true,
    };
    vi.mocked(fake.controlPlane.getStatus).mockResolvedValue({
      phase: "stopped",
    });
    vi.mocked(fake.controlPlane.start).mockRejectedValue(startError);

    await act(async () => {
      await expect(retry?.()).rejects.toEqual(startError);
    });
    expect(readValue()).toEqual({
      state: { phase: "failed", error: startError },
    });
  });

  test("a later event supersedes a stale start completion", async () => {
    const pendingStart = deferred<AgentServerConnection>();
    const fake = createFakeControlPlane({ startPromise: pendingStart.promise });
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() =>
      expect(readValue().state.phase).toBe("startingAgentServer"),
    );
    act(() =>
      fake.emit({
        phase: "failed",
        error: {
          category: "serverExited",
          message: "The local Agent Server exited.",
          retryable: true,
        },
      }),
    );

    await act(async () => pendingStart.resolve(connection));

    expect(readValue().state.phase).toBe("failed");
  });

  test("an intermediate event does not discard the awaited ready response", async () => {
    const pendingStart = deferred<AgentServerConnection>();
    const fake = createFakeControlPlane({ startPromise: pendingStart.promise });
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() =>
      expect(readValue().state.phase).toBe("startingAgentServer"),
    );

    act(() => fake.emit({ phase: "waitingForReadiness" }));
    expect(readValue().state.phase).toBe("waitingForReadiness");
    await act(async () => pendingStart.resolve(connection));

    expect(readValue().state.phase).toBe("ready");
    expect(readValue().lastReadyConnection).toEqual(connection);
  });

  test("unmount unsubscribes without stopping and ignores late async completion", async () => {
    const pendingStatus = deferred<AgentServerLifecycleSnapshot>();
    const fake = createFakeControlPlane({
      statusPromise: pendingStatus.promise,
    });
    const view = render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(fake.controlPlane.getStatus).toHaveBeenCalled());

    view.unmount();
    await act(async () => pendingStatus.resolve({ phase: "stopped" }));

    expect(fake.unsubscribe).toHaveBeenCalledOnce();
    expect(fake.controlPlane.start).not.toHaveBeenCalled();
    expect(fake.controlPlane.stop).not.toHaveBeenCalled();
  });

  test("unmount rejects an active retry and ignores its late connection", async () => {
    const pendingStart = deferred<AgentServerConnection>();
    const fake = createFakeControlPlane({
      status: {
        phase: "failed",
        error: {
          category: "serverExited",
          message: "The local Agent Server exited.",
          retryable: true,
        },
      },
      startPromise: pendingStart.promise,
    });
    let retry: (() => Promise<void>) | undefined;
    const view = render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    vi.mocked(fake.controlPlane.getStatus).mockResolvedValue({
      phase: "waitingForReadiness",
    });

    const retryPromise =
      retry?.() ?? Promise.reject(new Error("missing retry"));
    await waitFor(() => expect(fake.controlPlane.start).toHaveBeenCalled());
    const rejected = expect(retryPromise).rejects.toMatchObject({
      category: "serverExited",
    });
    view.unmount();

    await rejected;
    await act(async () => pendingStart.resolve(connection));
    expect(fake.controlPlane.stop).not.toHaveBeenCalled();
  });

  test("StrictMode releases a late first subscription without stopping the server", async () => {
    const subscriptions: Array<ReturnType<typeof deferred<() => void>>> = [];
    const firstUnlisten = vi.fn();
    const secondUnlisten = vi.fn();
    const controlPlane: AgentServerControlPlane = {
      subscribe: vi.fn(() => {
        const next = deferred<() => void>();
        subscriptions.push(next);
        return next.promise;
      }),
      getStatus: vi.fn(async (): Promise<AgentServerLifecycleSnapshot> => ({
        phase: "ready",
        connection,
      })),
      start: vi.fn(async () => connection),
      stop: vi.fn(async () => undefined),
    };
    const view = render(
      <StrictMode>
        <DesktopBootstrapProvider controlPlane={controlPlane}>
          <Probe />
        </DesktopBootstrapProvider>
      </StrictMode>,
    );
    expect(subscriptions).toHaveLength(2);

    await act(async () => {
      subscriptions[0]?.resolve(firstUnlisten);
      subscriptions[1]?.resolve(secondUnlisten);
    });
    await waitFor(() => expect(readValue().state.phase).toBe("ready"));

    expect(firstUnlisten).toHaveBeenCalledOnce();
    expect(controlPlane.getStatus).toHaveBeenCalledOnce();
    view.unmount();
    expect(secondUnlisten).toHaveBeenCalledOnce();
    expect(controlPlane.stop).not.toHaveBeenCalled();
  });
});
