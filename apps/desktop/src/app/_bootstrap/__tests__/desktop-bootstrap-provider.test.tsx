import type {
  AgentServerConnection,
  AgentServerControlPlane,
  AgentServerLifecycleSnapshot,
  AgentServerPublicError,
} from "@/app/_bootstrap/agent-server-control-plane";
import { useDesktopBootstrap } from "@/app/_bootstrap/desktop-bootstrap-context";
import { DesktopBootstrapProvider } from "@/app/_bootstrap/desktop-bootstrap-provider";
import { act, render, screen, waitFor } from "@testing-library/react";
import { useEffect } from "react";

const connection: AgentServerConnection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
};

function createFakeControlPlane(
  initialStatus: AgentServerLifecycleSnapshot = { phase: "stopped" },
) {
  let listener: ((snapshot: AgentServerLifecycleSnapshot) => void) | undefined;
  const order: string[] = [];
  const unsubscribe = jest.fn();
  const controlPlane: AgentServerControlPlane = {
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
  useEffect(() => onRetry?.(value.retry), [onRetry, value.retry]);
  return <output aria-label="bootstrap-state">{JSON.stringify(value)}</output>;
}

function readValue() {
  return JSON.parse(
    screen.getByLabelText("bootstrap-state").textContent ?? "",
  ) as { state: { phase: string; error?: AgentServerPublicError } };
}

describe("DesktopBootstrapProvider", () => {
  test("subscribes before status and starts only from stopped", async () => {
    const fake = createFakeControlPlane();
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );

    await waitFor(() => expect(readValue().state.phase).toBe("ready"));
    expect(fake.order).toEqual(["subscribe", "getStatus", "start"]);
  });

  test("projects lifecycle events without retaining a stale connection", async () => {
    const fake = createFakeControlPlane({ phase: "ready", connection });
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
    });
  });

  test("retry queries first and starts after a stopped status", async () => {
    const fake = createFakeControlPlane({
      phase: "failed",
      error: {
        category: "readinessTimeout",
        message: "Timed out.",
        retryable: true,
      },
    });
    let retry: (() => Promise<void>) | undefined;
    render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe onRetry={(value) => (retry = value)} />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("failed"));
    jest
      .mocked(fake.controlPlane.getStatus)
      .mockImplementationOnce(async () => {
        fake.order.push("getStatus");
        return { phase: "stopped" };
      });
    fake.order.length = 0;

    await act(async () => retry?.());

    expect(fake.order).toEqual(["getStatus", "start"]);
    expect(readValue().state.phase).toBe("ready");
  });

  test("unmount unsubscribes without stopping the Tauri owner", async () => {
    const fake = createFakeControlPlane({ phase: "ready", connection });
    const view = render(
      <DesktopBootstrapProvider controlPlane={fake.controlPlane}>
        <Probe />
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(readValue().state.phase).toBe("ready"));

    view.unmount();

    expect(fake.unsubscribe).toHaveBeenCalledTimes(1);
    expect(fake.controlPlane.stop).not.toHaveBeenCalled();
  });
});
