import { render, screen } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, test } from "vitest";

import { ThreadList } from "@/components/assistant-ui/thread-list";
import type { AppConfig } from "@/config/env";
import { ChatRuntimeProvider } from "@/features/chat/components/chat-runtime-provider";

import {
  ChatSidebar,
  ChatWorkspace,
} from "@/features/chat/components/chat-workspace";
import { renderWithRuntime } from "@/testing/render-with-runtime";

const requests: string[] = [];
const server = setupServer(
  http.post("http://127.0.0.1:2024/threads/search", ({ request }) => {
    requests.push(request.url);

    return HttpResponse.json([]);
  }),
);
const appConfig: AppConfig = {
  langGraphApiUrl: "http://127.0.0.1:2024",
  langGraphAssistantId: "agent",
};

beforeAll(() => {
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => {
  requests.splice(0);
  server.resetHandlers();
});

afterAll(() => {
  server.close();
});

describe("ChatWorkspace", () => {
  test("renders only the current conversation region", () => {
    renderWithRuntime(<ChatWorkspace />);

    expect(
      screen.getByRole("region", { name: "当前对话" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "工程任务列表" }),
    ).toBeNull();
    expect(screen.queryByRole("textbox", { name: "发送消息" })).toBeNull();
  });

  test("uses the label 对话历史 in the sidebar", () => {
    renderWithRuntime(<ChatSidebar />);

    expect(screen.getByText("对话历史")).toBeInTheDocument();
    expect(screen.queryByText("Thread", { exact: true })).toBeNull();
  });

  test("lists Agent Server chat sessions without any Assistant Cloud request", async () => {
    render(
      <ChatRuntimeProvider config={appConfig}>
        <ThreadList />
      </ChatRuntimeProvider>,
    );

    await expect
      .poll(() => requests)
      .toContain("http://127.0.0.1:2024/threads/search");
    expect(requests.every((url) => !url.includes("assistant-cloud"))).toBe(
      true,
    );
  });
});
