// @vitest-environment jsdom

import { setupServer } from "msw/node";
import { useEffect, type PropsWithChildren } from "react";
import { act, render, screen, waitFor } from "@testing-library/react";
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

import {
  type ConversationAvailability,
  useConversationAvailability,
} from "@/features/conversation/runtime/conversation-availability";
import { ConversationRuntimeBoundary } from "@/features/conversation/runtime/conversation-runtime-boundary";
import { ConversationSurface } from "@/features/conversation/ui/conversation-surface";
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

function RuntimeState() {
  const isRunning = useAuiState((aui) => aui.thread.isRunning);
  const messageCount = useAuiState((aui) => aui.thread.messages.length);
  return (
    <output data-testid="runtime-state">
      {isRunning ? "running" : "stopped"}:{messageCount}
    </output>
  );
}

function RetryControl() {
  const aui = useAui();
  const availability = useConversationAvailability();
  return (
    <button
      type="button"
      onClick={async () => {
        if ("retry" in availability && availability.retry) {
          await availability.retry();
        }
        await aui.threads.reload();
        await aui.threads.reloadMainThread();
      }}
    >
      重试连接
    </button>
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
        <RetryControl />
      </RuntimeProbe>
    </ConversationRuntimeBoundary>,
  );
}

function testMessage(text: string) {
  return { role: "user" as const, content: [{ type: "text" as const, text }] };
}

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  runtimeCapture = undefined;
});
afterAll(() => server.close());

describe("Conversation runtime recovery", () => {
  test("renders streamed content incrementally and Stop cancels the active run", async () => {
    fixture = createAgentServerFixture();
    fixture.setStreamDelay(20);
    server.use(...fixture.handlers);
    renderBoundary({ status: "ready" });
    await waitFor(() => expect(runtimeCapture).toBeDefined());

    act(() => {
      runtimeCapture?.thread.append(testMessage("长回答"));
    });
    await waitFor(() =>
      expect(screen.getByText("已收到：长回答")).toBeVisible(),
    );
    expect(screen.getByTestId("runtime-state")).toHaveTextContent("running");

    act(() => {
      runtimeCapture?.thread.cancelRun();
    });
    await waitFor(() =>
      expect(
        fixture.requests.some((request) => request.url.includes("/cancel")),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(screen.getByTestId("runtime-state")).toHaveTextContent("stopped"),
    );
  });

  test("keeps received messages mounted and disables the composer while degraded", async () => {
    fixture = createAgentServerFixture();
    const thread = fixture.seedThread("degraded-thread", [
      { id: "u-1", type: "human", content: "已发送" },
      { id: "a-1", type: "ai", content: "已接收" },
    ]);
    server.use(...fixture.handlers);
    const view = renderBoundary({ status: "ready" });
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    await act(async () => {
      await runtimeCapture?.threads.switchToThread(thread.thread_id);
    });
    await waitFor(() => expect(screen.getByText("已接收")).toBeVisible());
    const originalThread = runtimeCapture?.thread;

    view.rerender(
      <ConversationRuntimeBoundary
        runtimeConfig={config}
        availability={{ status: "degraded", retry: vi.fn(async () => {}) }}
      >
        <RuntimeProbe>
          <ConversationSurface />
          <RuntimeState />
        </RuntimeProbe>
      </ConversationRuntimeBoundary>,
    );
    expect(screen.getByText("已接收")).toBeVisible();
    expect(screen.getByRole("textbox", { name: "发送消息" })).toBeDisabled();
    expect(runtimeCapture?.thread).toBe(originalThread);

    view.rerender(
      <ConversationRuntimeBoundary
        runtimeConfig={config}
        availability={{ status: "ready" }}
      >
        <RuntimeProbe>
          <ConversationSurface />
          <RuntimeState />
        </RuntimeProbe>
      </ConversationRuntimeBoundary>,
    );
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "发送消息" })).toBeEnabled(),
    );
  });

  test("retry reloads authoritative list and main thread without resending the last message", async () => {
    fixture = createAgentServerFixture();
    const thread = fixture.seedThread("retry-thread", [
      { id: "u-1", type: "human", content: "不要重复" },
      { id: "a-1", type: "ai", content: "只保留一次" },
    ]);
    server.use(...fixture.handlers);
    const retry = vi.fn(async () => {});
    const view = renderBoundary({ status: "degraded", retry });
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    await act(async () => {
      await runtimeCapture?.threads.switchToThread(thread.thread_id);
    });
    await waitFor(() => expect(screen.getByText("只保留一次")).toBeVisible());
    const runStartsBefore = fixture.requests.filter(
      (request) =>
        (request.body as { method?: string })?.method === "run.start",
    ).length;

    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "重试连接" }));
    expect(retry).toHaveBeenCalledTimes(1);
    expect(
      fixture.countRequests("POST", "/threads/search"),
    ).toBeGreaterThanOrEqual(2);
    expect(
      fixture.countRequests("GET", "/threads/retry-thread/state"),
    ).toBeGreaterThanOrEqual(2);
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
