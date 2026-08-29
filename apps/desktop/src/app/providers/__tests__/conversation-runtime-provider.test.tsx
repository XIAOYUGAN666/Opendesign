import { render, screen, waitFor } from "@testing-library/react";
import { type PropsWithChildren } from "react";
import { beforeEach, describe, expect, test, vi } from "vitest";

type RuntimeOptions = {
  readonly unstable_threadListAdapter?: unknown;
};

const runtimeMocks = vi.hoisted(() => ({
  useStreamRuntime: vi.fn<(options: RuntimeOptions) => { runtimeId: string }>(
    () => ({ runtimeId: "runtime" }),
  ),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: runtimeMocks.useStreamRuntime,
}));

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const original = await importOriginal<typeof import("@assistant-ui/react")>();
  return {
    ...original,
    AssistantRuntimeProvider: ({ children }: PropsWithChildren) => (
      <div data-testid="assistant-runtime-provider">{children}</div>
    ),
  };
});

import type {
  AgentServerControlPlane,
  AgentServerLifecycleSnapshot,
} from "@/app/bootstrap/agent-server-control-plane";
import { DesktopBootstrapProvider } from "@/app/bootstrap/desktop-bootstrap-provider";
import { AppConversationRuntimeProvider } from "@/app/providers/conversation-runtime-provider";
import { useConversationAvailability } from "@/features/conversation/runtime/conversation-availability";

const readyConnection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
} as const;

function AvailabilityProbe() {
  const availability = useConversationAvailability();
  return <output data-testid="availability">{availability.status}</output>;
}

function controlPlane(initial: AgentServerLifecycleSnapshot) {
  let listener: ((snapshot: AgentServerLifecycleSnapshot) => void) | undefined;
  const value: AgentServerControlPlane = {
    subscribe: vi.fn(async (nextListener) => {
      listener = nextListener;
      return () => undefined;
    }),
    getStatus: vi.fn(async () => initial),
    start: vi.fn(async () => readyConnection),
    stop: vi.fn(async () => undefined),
  };

  return {
    value,
    emit(snapshot: AgentServerLifecycleSnapshot) {
      listener?.(snapshot);
    },
  };
}

function renderProviders(fake: AgentServerControlPlane) {
  return render(
    <DesktopBootstrapProvider controlPlane={fake}>
      <AppConversationRuntimeProvider>
        <AvailabilityProbe />
        <span>应用内容</span>
      </AppConversationRuntimeProvider>
    </DesktopBootstrapProvider>,
  );
}

beforeEach(() => {
  runtimeMocks.useStreamRuntime.mockClear();
});

describe("AppConversationRuntimeProvider", () => {
  test("keeps application content available before the first ready connection", async () => {
    const fake = controlPlane({
      phase: "failed",
      error: {
        category: "invalidLauncherConfig",
        message: "The local Agent Server launcher configuration is invalid.",
        retryable: false,
      },
    });

    renderProviders(fake.value);

    expect(screen.getByText("应用内容")).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByTestId("availability")).toHaveTextContent(
        "unavailable",
      ),
    );
    expect(
      screen.queryByTestId("assistant-runtime-provider"),
    ).not.toBeInTheDocument();
  });

  test("maps a later failure to degraded without discarding the ready runtime", async () => {
    const fake = controlPlane({ phase: "ready", connection: readyConnection });
    renderProviders(fake.value);

    await waitFor(() =>
      expect(screen.getByTestId("availability")).toHaveTextContent("ready"),
    );
    const provider = screen.getByTestId("assistant-runtime-provider");
    const adapter =
      runtimeMocks.useStreamRuntime.mock.calls.at(-1)?.[0]
        ?.unstable_threadListAdapter;

    fake.emit({
      phase: "failed",
      error: {
        category: "serverExited",
        message: "The local Agent Server exited.",
        retryable: true,
      },
    });

    await waitFor(() =>
      expect(screen.getByTestId("availability")).toHaveTextContent("degraded"),
    );
    expect(screen.getByTestId("assistant-runtime-provider")).toBe(provider);
    expect(
      runtimeMocks.useStreamRuntime.mock.calls.at(-1)?.[0]
        ?.unstable_threadListAdapter,
    ).toBe(adapter);
  });
});
