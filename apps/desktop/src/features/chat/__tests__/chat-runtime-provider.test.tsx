import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useAui } from "@assistant-ui/react";
import type { Thread } from "@langchain/langgraph-sdk";
import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, test } from "vitest";

import type { AppConfig } from "@/config/env";
import { Button } from "@/components/ui/button";
import {
  ChatComposer,
  ChatSubmissionProvider,
} from "@/features/chat/components/chat-composer";
import { ChatRuntimeProvider } from "@/features/chat/components/chat-runtime-provider";
import { ChatSidebar } from "@/features/chat/components/chat-sidebar";
import { ChatWorkspace } from "@/features/chat/components/chat-workspace";

const agentServerUrl = "http://127.0.0.1:2024";
const appConfig: AppConfig = {
  langGraphApiUrl: agentServerUrl,
  langGraphAssistantId: "agent",
};

function createThread(
  threadId: string,
  metadata: Record<string, unknown> = {},
): Thread {
  return {
    thread_id: threadId,
    created_at: "2026-08-04T00:00:00Z",
    updated_at: "2026-08-04T01:02:03Z",
    state_updated_at: "2026-08-04T01:02:03Z",
    metadata,
    status: "idle",
    values: { messages: [] },
    interrupts: {},
  };
}

class AgentServerFixture {
  readonly createdThreadIds: string[] = [];
  readonly runThreadIds: string[] = [];
  readonly threads = new Map<string, Thread>();
  createAttempts = 0;
  failNextCreate = false;

  reset() {
    this.createdThreadIds.splice(0);
    this.runThreadIds.splice(0);
    this.threads.clear();
    this.createAttempts = 0;
    this.failNextCreate = false;
  }

  create() {
    this.createAttempts += 1;

    if (this.failNextCreate) {
      this.failNextCreate = false;
      return undefined;
    }

    const threadId = `created-chat-${this.createdThreadIds.length + 1}`;
    const record = createThread(threadId);

    this.createdThreadIds.push(threadId);
    this.threads.set(threadId, record);

    return record;
  }
}

const fixture = new AgentServerFixture();

function readThreadId(
  params: Readonly<Record<string, string | readonly string[] | undefined>>,
) {
  const threadId = params.threadId;

  if (typeof threadId !== "string") {
    throw new Error("Expected a single thread ID path parameter.");
  }

  return threadId;
}

function openEventStream() {
  return new HttpResponse(
    new ReadableStream<Uint8Array>({
      cancel() {},
    }),
    { headers: { "content-type": "text/event-stream" } },
  );
}

const server = setupServer(
  http.post(`${agentServerUrl}/threads/search`, () => {
    return HttpResponse.json([...fixture.threads.values()]);
  }),
  http.post(`${agentServerUrl}/threads`, () => {
    const created = fixture.create();

    return created
      ? HttpResponse.json(created)
      : HttpResponse.json({ detail: "create failed" });
  }),
  http.get(`${agentServerUrl}/threads/:threadId`, ({ params }) => {
    const record = fixture.threads.get(readThreadId(params));

    return record
      ? HttpResponse.json(record)
      : HttpResponse.json({ detail: "not found" }, { status: 404 });
  }),
  http.get(`${agentServerUrl}/threads/:threadId/state`, ({ params }) => {
    const record = fixture.threads.get(readThreadId(params));

    return record
      ? HttpResponse.json({
          values: record.values,
          next: [],
          tasks: [],
          metadata: {},
          created_at: record.created_at,
        })
      : HttpResponse.json({ detail: "not found" }, { status: 404 });
  }),
  http.post(`${agentServerUrl}/threads/:threadId/history`, ({ params }) => {
    return fixture.threads.has(readThreadId(params))
      ? HttpResponse.json([])
      : HttpResponse.json({ detail: "not found" }, { status: 404 });
  }),
  http.post(`${agentServerUrl}/threads/:threadId/commands`, ({ params }) => {
    fixture.runThreadIds.push(readThreadId(params));

    return new HttpResponse(null, { status: 204 });
  }),
  http.post(`${agentServerUrl}/threads/:threadId/stream/events`, () => {
    return openEventStream();
  }),
);

function ChatLifecycleHarness() {
  const aui = useAui();

  return (
    <ChatSubmissionProvider>
      <Button onClick={() => aui.threads.switchToNewThread()}>新对话</Button>
      <ChatSidebar />
      <ChatWorkspace />
      <ChatComposer />
    </ChatSubmissionProvider>
  );
}

function renderChatWorkspace() {
  return (
    <ChatRuntimeProvider config={appConfig}>
      <ChatLifecycleHarness />
    </ChatRuntimeProvider>
  );
}

beforeAll(() => {
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => {
  fixture.reset();
  server.resetHandlers();
});

afterAll(() => {
  server.close();
});

describe("ChatRuntimeProvider chat lifecycle", () => {
  test("keeps a new chat session lazy until its first message", async () => {
    const user = userEvent.setup();
    render(renderChatWorkspace());
    await user.click(screen.getByRole("button", { name: "新对话" }));

    expect(fixture.createdThreadIds).toEqual([]);
  });

  test("uses one server thread ID for the first chat message", async () => {
    const user = userEvent.setup();
    render(renderChatWorkspace());
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "创建平台设计对话",
    );
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(fixture.createdThreadIds).toHaveLength(1);
      expect(fixture.runThreadIds).toEqual(fixture.createdThreadIds);
    });
  });

  test("shares first-send initialization across Enter and the send button", async () => {
    const user = userEvent.setup();
    render(renderChatWorkspace());
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "只创建一次",
    );
    await Promise.all([
      user.keyboard("{Enter}"),
      user.click(screen.getByRole("button", { name: "发送" })),
    ]);

    await waitFor(() => {
      expect(fixture.createdThreadIds).toHaveLength(1);
      expect(fixture.runThreadIds).toEqual(fixture.createdThreadIds);
    });
  });

  test("continues an existing chat session without creating a replacement", async () => {
    const user = userEvent.setup();
    fixture.threads.set(
      "existing-chat",
      createThread("existing-chat", { opendesign_title: "既有结构方案" }),
    );

    render(renderChatWorkspace());
    await user.click(
      await screen.findByRole("button", { name: "既有结构方案" }),
    );
    await user.type(
      screen.getByRole("textbox", { name: "发送消息" }),
      "继续校核",
    );
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(fixture.runThreadIds).toEqual(["existing-chat"]);
    });
    expect(fixture.createdThreadIds).toEqual([]);
  });

  test("keeps failed first-send text for retry without starting a run", async () => {
    const user = userEvent.setup();
    fixture.failNextCreate = true;

    render(renderChatWorkspace());
    const composer = screen.getByRole("textbox", { name: "发送消息" });
    await user.type(composer, "创建失败后保留");
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(fixture.createAttempts).toBe(1);
    });
    expect(composer).toHaveValue("创建失败后保留");
    expect(fixture.runThreadIds).toEqual([]);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "无法创建新对话，请重试。",
    );

    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(fixture.createdThreadIds).toHaveLength(1);
      expect(fixture.runThreadIds).toEqual(fixture.createdThreadIds);
    });
  });
});
