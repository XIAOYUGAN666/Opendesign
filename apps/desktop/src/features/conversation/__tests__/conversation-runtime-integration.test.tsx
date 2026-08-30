// @vitest-environment jsdom

import { setupServer } from "msw/node";
import { useEffect, type PropsWithChildren, type ReactNode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, afterEach, beforeAll, describe, expect, test } from "vitest";
import { useAui } from "@assistant-ui/react";

import { ConversationRuntimeBoundary } from "@/features/conversation/runtime/conversation-runtime-boundary";
import { ConversationAvailabilityContext } from "@/features/conversation/runtime/conversation-availability";
import { ConversationSurface } from "@/features/conversation/ui/conversation-surface";
import { NewConversationButton } from "@/features/conversation/ui/new-conversation-button";
import { ThreadHistorySection } from "@/features/conversation/ui/thread-history-section";
import {
  createAgentServerFixture,
  type AgentServerFixture,
} from "./agent-server-fixture";

const server = setupServer();
const config = { apiUrl: "http://127.0.0.1:2024", assistantId: "agent" };

let fixture: AgentServerFixture;

function RuntimeProbe({ children }: PropsWithChildren) {
  const aui = useAui();
  useEffect(() => {
    runtimeCapture = aui;
  }, [aui]);
  return <>{children}</>;
}

let runtimeCapture: ReturnType<typeof useAui> | undefined;

function renderRuntime(children: ReactNode) {
  return render(
    <ConversationRuntimeBoundary
      runtimeConfig={config}
      availability={{ status: "ready" }}
    >
      <RuntimeProbe>{children}</RuntimeProbe>
    </ConversationRuntimeBoundary>,
  );
}

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  runtimeCapture = undefined;
});
afterAll(() => server.close());

describe("Conversation runtime against an Agent Server fixture", () => {
  test("creates one durable thread for a first send and renders the answer", async () => {
    fixture = createAgentServerFixture();
    server.use(...fixture.handlers);
    renderRuntime(
      <ConversationAvailabilityContext value={{ status: "ready" }}>
        <ConversationSurface />
      </ConversationAvailabilityContext>,
    );

    await waitFor(() => expect(runtimeCapture).toBeDefined());
    const user = userEvent.setup();
    const input = screen.getByRole("textbox", { name: "发送消息" });
    await user.type(input, "生成钢结构说明");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() =>
      expect(fixture.countRequests("POST", "/threads")).toBe(1),
    );
    await waitFor(() =>
      expect(
        fixture.requests.some(
          (request) =>
            request.url.endsWith("/commands") &&
            (request.body as { method?: string })?.method === "run.start",
        ),
      ).toBe(true),
    );
    expect(fixture.threads.size).toBe(1);
    await waitFor(() =>
      expect(screen.getByText("已收到：生成钢结构说明")).toBeVisible(),
    );
    const forbiddenCloudHost = ["assistant", "cloud"].join("-");
    expect(
      fixture.requests.map((request) => request.url).join("\n"),
    ).not.toContain(forbiddenCloudHost);
  });

  test("keeps Enter and Send initialization serialized to one server thread", async () => {
    fixture = createAgentServerFixture();
    server.use(...fixture.handlers);
    renderRuntime(
      <ConversationAvailabilityContext value={{ status: "ready" }}>
        <ConversationSurface />
      </ConversationAvailabilityContext>,
    );
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    const user = userEvent.setup();
    const input = screen.getByRole("textbox", { name: "发送消息" });
    await user.type(input, "一次发送");
    const send = screen.getByRole("button", { name: "发送" });

    await Promise.all([user.keyboard("{Enter}"), user.click(send)]);

    await waitFor(() => expect(fixture.threads.size).toBe(1));
    expect(fixture.countRequests("POST", "/threads")).toBe(1);
  });

  test("switches to an independent second thread and hydrates an existing thread", async () => {
    fixture = createAgentServerFixture();
    fixture.seedThread(
      "existing-thread",
      [
        { id: "old-user", type: "human", content: "旧问题" },
        { id: "old-ai", type: "ai", content: "旧回答" },
      ],
      { opendesign_title: "已保存线程" },
    );
    server.use(...fixture.handlers);
    const view = renderRuntime(
      <ConversationAvailabilityContext value={{ status: "ready" }}>
        <ConversationSurface />
        <ThreadHistorySection />
        <NewConversationButton />
      </ConversationAvailabilityContext>,
    );
    await waitFor(() => expect(runtimeCapture).toBeDefined());

    const user = userEvent.setup();
    await waitFor(() => expect(screen.getByText("已保存线程")).toBeVisible());
    await user.click(screen.getByText("已保存线程"));
    await waitFor(() => expect(screen.getByText("旧回答")).toBeVisible());
    await user.click(screen.getByRole("button", { name: "新对话" }));
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "新线程问题",
    );
    await user.click(screen.getByRole("button", { name: "发送" }));
    await waitFor(() => expect(fixture.threads.size).toBe(2));
    await waitFor(() =>
      expect(screen.getByText("已收到：新线程问题")).toBeVisible(),
    );

    const threadIds = [...fixture.threads.keys()];
    expect(threadIds).toContain("existing-thread");
    expect(threadIds).toContain("fixture-thread-1");
    expect(fixture.getThread("existing-thread")?.values.messages).toHaveLength(
      2,
    );
    view.unmount();
  });

  test("remounts and rehydrates server messages and metadata without a client store", async () => {
    fixture = createAgentServerFixture();
    fixture.seedThread(
      "reload-thread",
      [
        { id: "user-1", type: "human", content: "恢复问题" },
        { id: "ai-1", type: "ai", content: "恢复回答" },
      ],
      { opendesign_title: "恢复线程" },
    );
    server.use(...fixture.handlers);
    const first = renderRuntime(
      <ConversationAvailabilityContext value={{ status: "ready" }}>
        <ConversationSurface />
        <ThreadHistorySection />
      </ConversationAvailabilityContext>,
    );
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    const user = userEvent.setup();
    await waitFor(() => expect(screen.getByText("恢复线程")).toBeVisible());
    await user.click(screen.getByText("恢复线程"));
    await waitFor(() => expect(screen.getByText("恢复回答")).toBeVisible());
    first.unmount();

    runtimeCapture = undefined;
    renderRuntime(
      <ConversationAvailabilityContext value={{ status: "ready" }}>
        <ConversationSurface />
        <ThreadHistorySection />
      </ConversationAvailabilityContext>,
    );
    await waitFor(() => expect(runtimeCapture).toBeDefined());
    await waitFor(() => expect(screen.getByText("恢复线程")).toBeVisible());
    await user.click(screen.getByText("恢复线程"));
    await waitFor(() => expect(screen.getByText("恢复回答")).toBeVisible());
    expect(
      fixture.countRequests("GET", "/threads/reload-thread/state"),
    ).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("恢复回答")).toBeVisible();
  });
});
