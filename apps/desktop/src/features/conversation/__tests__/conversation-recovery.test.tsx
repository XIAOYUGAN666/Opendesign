// @vitest-environment jsdom

import { setupServer } from "msw/node";
import { useEffect, type PropsWithChildren } from "react";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  test,
  vi,
} from "vitest";
import { useAui, useAuiState } from "@assistant-ui/react";

const tauri = vi.hoisted(() => ({
  invoke: vi.fn(),
  listen: vi.fn(),
}));

vi.mock("@tauri-apps/api/core", () => ({ invoke: tauri.invoke }));
vi.mock("@tauri-apps/api/event", () => ({ listen: tauri.listen }));

import type {
  AgentServerConnection,
  AgentServerLifecycleSnapshot,
} from "@/app/bootstrap/agent-server-control-plane";
import { createTauriAgentServerControlPlane } from "@/app/bootstrap/agent-server-control-plane";
import { DesktopBootstrapProvider } from "@/app/bootstrap/desktop-bootstrap-provider";
import { AppConversationRuntimeProvider } from "@/app/providers/conversation-runtime-provider";

import {
  type ConversationAvailability,
  useOptionalConversationAvailability,
} from "@/features/conversation/runtime/conversation-availability";
import { ConversationRuntimeBoundary } from "@/features/conversation/runtime/conversation-runtime-boundary";
import { ConversationSurface } from "@/features/conversation/ui/conversation-surface";
import { ThreadHistorySection } from "@/features/conversation/ui/thread-history-section";
import {
  createAgentServerFixture,
  type AgentServerFixture,
} from "./agent-server-fixture";

const server = setupServer();
const config = { apiUrl: "http://127.0.0.1:2024", assistantId: "agent" };
let fixture: AgentServerFixture;
let runtimeCapture: ReturnType<typeof useAui> | undefined;

function RuntimeProbe({ children }: PropsWithChildren) {
  const aui = useAui();
  useEffect(() => {
    runtimeCapture = aui;
  }, [aui]);
  return <>{children}</>;
}

function OptionalRuntimeProbe({ children }: PropsWithChildren) {
  const availability = useOptionalConversationAvailability();
  if (!availability || availability.status === "unavailable") return null;
  return <RuntimeProbe>{children}</RuntimeProbe>;
}

function RuntimeState() {
  const isRunning = useAuiState((aui) => aui.thread.isRunning);
  const messageCount = useAuiState((aui) => aui.thread.messages.length);
  return (
    <output data-testid="runtime-state">
      {isRunning ? "running" : "stopped"}:{messageCount}
    </output>
  );
}

function renderBoundary(availability: ConversationAvailability) {
  return render(
    <ConversationRuntimeBoundary
      runtimeConfig={config}
      availability={availability}
    >
      <RuntimeProbe>
        <ConversationSurface />
        <RuntimeState />
        <ThreadHistorySection />
      </RuntimeProbe>
    </ConversationRuntimeBoundary>,
  );
}

const connection: AgentServerConnection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
};

function createLifecycleControlPlane() {
  let eventHandler: ((event: { payload: unknown }) => void) | undefined;
  let statusCalls = 0;
  let releaseStart!: () => void;
  const startGate = new Promise<void>((resolve) => {
    releaseStart = resolve;
  });
  tauri.invoke.mockImplementation(async (command: string) => {
    if (command === "get_agent_server_status") {
      statusCalls += 1;
      return statusCalls === 1
        ? { phase: "ready", connection }
        : { phase: "starting" };
    }
    if (command === "start_agent_server") {
      await startGate;
      return connection;
    }
    return null;
  });
  tauri.listen.mockImplementation(
    async (
      _eventName: string,
      handler: (event: { payload: unknown }) => void,
    ) => {
      eventHandler = handler;
      return () => {
        eventHandler = undefined;
      };
    },
  );
  const controlPlane = createTauriAgentServerControlPlane();

  return {
    controlPlane,
    releaseStart,
    emit(snapshot: AgentServerLifecycleSnapshot) {
      eventHandler?.({ payload: snapshot });
    },
  };
}

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  cleanup();
  // Keep the just-used fixture installed through unmount. The LangGraph
  // stream controller may issue one final abort/reconnect request after
  // React cleanup; resetting first would turn that expected teardown into an
  // MSW unhandled-request failure.
  server.resetHandlers(...fixture.handlers);
  tauri.invoke.mockReset();
  tauri.listen.mockReset();
  runtimeCapture = undefined;
});
afterAll(() => server.close());

describe("Conversation runtime recovery", () => {
  test("renders streamed content incrementally and then completes the answer", async () => {
    fixture = createAgentServerFixture();
    fixture.setStreamPauseAfter(5);
    server.use(...fixture.handlers);
    renderBoundary({ status: "ready" });
    await waitFor(() => expect(runtimeCapture).toBeDefined());

    const user = userEvent.setup();
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "长回答",
    );
    await user.click(screen.getByRole("button", { name: "发送" }));
    await waitFor(() => expect(screen.getByText("已收")).toBeVisible());
    expect(screen.queryByText("已收到：长回答")).toBeNull();
    fixture.resumeStream();
    await waitFor(() =>
      expect(screen.getByText("已收到：长回答")).toBeVisible(),
    );
  });

  test("Stop aborts an active streamed run through the Composer", async () => {
    fixture = createAgentServerFixture();
    fixture.setStreamPauseAfter(5);
    server.use(...fixture.handlers);
    renderBoundary({ status: "ready" });
    await waitFor(() => expect(runtimeCapture).toBeDefined());

    const user = userEvent.setup();
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "停止回答",
    );
    await user.click(screen.getByRole("button", { name: "发送" }));
    await waitFor(() => expect(screen.getByText("已收")).toBeVisible());
    await user.click(screen.getByRole("button", { name: "停止生成" }));
    await waitFor(() =>
      expect(
        fixture.requests.some((request) => request.url.includes("/cancel")),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(screen.getByTestId("runtime-state")).toHaveTextContent("stopped"),
    );
    fixture.resumeStream();
  });

  test("retains partial content across transport loss and bootstrap recovery", async () => {
    fixture = createAgentServerFixture();
    fixture.setStreamFailureAfter(5);
    server.use(...fixture.handlers);
    const lifecycle = createLifecycleControlPlane();
    render(
      <DesktopBootstrapProvider controlPlane={lifecycle.controlPlane}>
        <AppConversationRuntimeProvider>
          <OptionalRuntimeProbe>
            <ConversationSurface />
            <RuntimeState />
          </OptionalRuntimeProbe>
        </AppConversationRuntimeProvider>
      </DesktopBootstrapProvider>,
    );
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    const user = userEvent.setup();
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "断流回答",
    );
    await user.click(screen.getByRole("button", { name: "发送" }));
    await waitFor(() => expect(screen.getByText("已收")).toBeVisible());
    await waitFor(() => expect(fixture.streamFailureCount).toBeGreaterThan(0));
    await new Promise<void>((resolve) => setTimeout(resolve, 100));
    const originalThread = runtimeCapture?.thread;
    const partialMessage = screen.getByText("已收");
    const assistantMessage = partialMessage.closest(
      '[data-slot="conversation-message"]',
    );
    expect(assistantMessage).not.toBeNull();
    const threadId = [...fixture.threads.keys()][0];
    expect(threadId).toBeDefined();
    const runStartsBefore = fixture.requests.filter(
      (request) =>
        (request.body as { method?: string })?.method === "run.start",
    ).length;
    const searchRequestsBefore = fixture.countRequests(
      "POST",
      "/threads/search",
    );
    const stateRequestsBefore = fixture.countRequests(
      "GET",
      `/threads/${threadId}/state`,
    );

    act(() =>
      lifecycle.emit({
        phase: "failed",
        error: {
          category: "serverExited",
          message: "The local Agent Server exited.",
          retryable: true,
        },
      }),
    );
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "发送消息" })).toBeDisabled(),
    );
    expect(screen.getByText("已收")).toBe(partialMessage);
    expect(runtimeCapture?.thread).toBe(originalThread);

    fixture.setStreamFailureAfter(undefined);
    fixture.promotePendingAssistant(threadId!);
    fixture.setStreamEventsEnabled(false);
    const releaseHydration = fixture.holdNextStateResponse();
    await user.click(screen.getByRole("button", { name: "重试连接" }));
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "发送消息" })).toBeDisabled(),
    );
    act(() => lifecycle.emit({ phase: "ready", connection }));
    lifecycle.releaseStart();
    await waitFor(() =>
      expect(fixture.countRequests("GET", `/threads/${threadId}/state`)).toBe(
        stateRequestsBefore + 1,
      ),
    );
    expect(screen.getByRole("textbox", { name: "发送消息" })).toBeDisabled();
    releaseHydration();
    await waitFor(() =>
      expect(fixture.countRequests("POST", "/threads/search")).toBe(
        searchRequestsBefore + 1,
      ),
    );
    await waitFor(() =>
      expect(fixture.countRequests("GET", `/threads/${threadId}/state`)).toBe(
        stateRequestsBefore + 1,
      ),
    );
    expect(
      fixture.requests.filter(
        (request) =>
          (request.body as { method?: string })?.method === "run.start",
      ),
    ).toHaveLength(runStartsBefore);
    const authoritativeMessages = fixture.authoritativeMessages(threadId!);
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "发送消息" })).toBeEnabled(),
    );
    await waitFor(() =>
      expect(screen.getByText("已收到：断流回答")).toBeVisible(),
    );
    expect(screen.getByTestId("runtime-state")).toHaveTextContent(
      `stopped:${authoritativeMessages.length}`,
    );
    expect(screen.queryByText("已收")).toBeNull();
    expect(runtimeCapture?.thread).toBe(originalThread);
    expect(
      screen
        .getByText("已收到：断流回答")
        .closest('[data-slot="conversation-message"]'),
    ).toBe(assistantMessage);
  });

  test("retry reloads authoritative list and main thread without resending the last message", async () => {
    fixture = createAgentServerFixture();
    fixture.seedThread("retry-thread", [
      { id: "u-1", type: "human", content: "不要重复" },
      { id: "a-1", type: "ai", content: "只保留一次" },
    ]);
    server.use(...fixture.handlers);
    const retry = vi.fn(async () => {});
    const view = renderBoundary({ status: "degraded", retry });
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    const user = userEvent.setup();
    await waitFor(() => expect(screen.getByText("新对话")).toBeVisible());
    await user.click(screen.getByText("新对话"));
    await waitFor(() => expect(screen.getByText("只保留一次")).toBeVisible());
    const runStartsBefore = fixture.requests.filter(
      (request) =>
        (request.body as { method?: string })?.method === "run.start",
    ).length;
    const searchRequestsBefore = fixture.countRequests(
      "POST",
      "/threads/search",
    );
    const stateRequestsBefore = fixture.countRequests(
      "GET",
      "/threads/retry-thread/state",
    );

    await user.click(screen.getByRole("button", { name: "重试连接" }));
    expect(retry).toHaveBeenCalledTimes(1);
    await waitFor(() =>
      expect(fixture.countRequests("POST", "/threads/search")).toBe(
        searchRequestsBefore + 1,
      ),
    );
    await waitFor(() =>
      expect(fixture.countRequests("GET", "/threads/retry-thread/state")).toBe(
        stateRequestsBefore + 1,
      ),
    );
    expect(
      fixture.requests.filter(
        (request) =>
          (request.body as { method?: string })?.method === "run.start",
      ),
    ).toHaveLength(runStartsBefore);
    expect(screen.getByText("只保留一次")).toBeVisible();
    view.unmount();
  });
});
