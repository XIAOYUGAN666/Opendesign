import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  deferred,
  jsonResponse,
  mockAdminFetch,
  readyKnowledgeStatus,
  streamMocks,
  submitMock,
} from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Chat layout", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("shows thread-scoped Dlubal and RFEM capability controls in chat", async () => {
    render(<ChatLayout />);

    const composerTools = await screen.findByTestId("thread-capability-controls");
    expect(within(composerTools).getByRole("button", { name: "联网搜索" })).toBeInTheDocument();
    expect(within(composerTools).getByRole("button", { name: "Dlubal 知识库" })).toBeInTheDocument();
    expect(within(composerTools).getByRole("button", { name: "连接 RFEM" })).toBeInTheDocument();
    expect(screen.queryByText("会话能力")).not.toBeInTheDocument();
  });

  it("does not keep the empty welcome panel visible while the first run is streaming", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const canvas = screen.getByTestId("conversation-canvas");
    expect(within(conversation).getByTestId("conversation-run-events")).toBeInTheDocument();
    expect(within(canvas).queryByRole("heading", { name: "OpenDesign Agent" })).not.toBeInTheDocument();
  });

  it("submits the input-area web search switch with the message", async () => {
    render(<ChatLayout />);

    const webSearchToggle = await screen.findByRole("button", { name: "联网搜索" });
    expect(webSearchToggle).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(webSearchToggle);
    expect(webSearchToggle).toHaveAttribute("aria-pressed", "true");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "查一下 LangChain Tavily 最新文档" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "查一下 LangChain Tavily 最新文档" }],
          web_search_enabled: true,
          dlubal_knowledge_enabled: false,
          rfem_mcp_enabled: false,
        }),
        expect.any(Object),
      );
    });
  });

  it("uses the visible draft capabilities when submitting immediately after starting a new thread", async () => {
    window.localStorage.setItem(
      "opendesign.thread.capabilities.draft",
      JSON.stringify({
        web_search_enabled: true,
        dlubal_knowledge_enabled: false,
        rfem_mcp_enabled: false,
      }),
    );
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "新聊天" }));
    const webSearchToggle = screen.getByRole("button", { name: "联网搜索" });
    expect(webSearchToggle).toHaveAttribute("aria-pressed", "true");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "现在南京是什么天气" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "现在南京是什么天气" }],
          web_search_enabled: true,
        }),
        expect.any(Object),
      );
    });
  });

  it("restores persisted thread capabilities from the backend before sending a message", async () => {
    const fetchMock = mockAdminFetch(readyKnowledgeStatus, {
      web_search_enabled: false,
      dlubal_knowledge_enabled: true,
      rfem_mcp_enabled: false,
    });

    render(<ChatLayout />);

    const dlubalToggle = await screen.findByRole("button", { name: "Dlubal 知识库" });

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({ method: "GET" }),
      );
    });
    await waitFor(() => {
      expect(dlubalToggle).toHaveAttribute("aria-pressed", "true");
    });

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "用已保存的 Dlubal 能力回答" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "用已保存的 Dlubal 能力回答" }],
          web_search_enabled: false,
          dlubal_knowledge_enabled: true,
          rfem_mcp_enabled: false,
        }),
        expect.any(Object),
      );
    });
  });

  it("does not let a stale backend capability restore overwrite user toggles made while it is pending", async () => {
    const capabilitiesRequest = deferred<Response>();
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
        return Promise.resolve(jsonResponse(readyKnowledgeStatus));
      }

      if (url.endsWith("/api/threads/thread-a/capabilities") && method === "GET") {
        return capabilitiesRequest.promise;
      }

      if (url.endsWith("/api/threads/thread-a/capabilities") && method === "PUT") {
        return Promise.resolve(jsonResponse({
          thread_id: "thread-a",
          ...JSON.parse(String(init?.body ?? "{}")),
        }));
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const webSearchToggle = await screen.findByRole("button", { name: "联网搜索" });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({ method: "GET" }),
      );
    });

    fireEvent.click(webSearchToggle);
    expect(webSearchToggle).toHaveAttribute("aria-pressed", "true");

    await act(async () => {
      capabilitiesRequest.resolve(jsonResponse({
        thread_id: "thread-a",
        web_search_enabled: false,
        dlubal_knowledge_enabled: false,
        rfem_mcp_enabled: false,
      }));
      await capabilitiesRequest.promise;
    });

    expect(webSearchToggle).toHaveAttribute("aria-pressed", "true");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "联网搜索不要被旧快照关掉" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "联网搜索不要被旧快照关掉" }],
          web_search_enabled: true,
          dlubal_knowledge_enabled: false,
          rfem_mcp_enabled: false,
        }),
        expect.any(Object),
      );
    });
  });

  it("keeps restored Dlubal capability disabled when the knowledge index is unavailable", async () => {
    const statusRequest = deferred<Response>();
    const capabilitiesRequest = deferred<Response>();
    const noIndexStatus = {
      status: "no_index",
      enabled_source_count: 1,
      indexed_source_count: 0,
      chunk_count: 0,
      last_indexed_at: null,
      latest_job: null,
      error: "需要重建索引",
    };
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
        return statusRequest.promise;
      }

      if (url.endsWith("/api/threads/thread-a/capabilities") && method === "GET") {
        return capabilitiesRequest.promise;
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const dlubalToggle = await screen.findByRole("button", { name: "Dlubal 知识库" });

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/status",
        expect.objectContaining({ method: "GET" }),
      );
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({ method: "GET" }),
      );
    });

    await act(async () => {
      statusRequest.resolve(jsonResponse(noIndexStatus));
      await statusRequest.promise;
    });
    await waitFor(() => {
      expect(dlubalToggle).toHaveTextContent("索引不可用");
    });

    await act(async () => {
      capabilitiesRequest.resolve(jsonResponse({
        thread_id: "thread-a",
        web_search_enabled: false,
        dlubal_knowledge_enabled: true,
        rfem_mcp_enabled: false,
      }));
      await capabilitiesRequest.promise;
    });

    await waitFor(() => {
      expect(dlubalToggle).toHaveAttribute("aria-pressed", "false");
    });
    expect(dlubalToggle).toHaveTextContent("索引不可用");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "索引不可用时不要恢复 Dlubal" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "索引不可用时不要恢复 Dlubal" }],
          dlubal_knowledge_enabled: false,
        }),
        expect.any(Object),
      );
    });
  });

  it("checks knowledge readiness before enabling Dlubal and persists thread capability", async () => {
    const fetchMock = mockAdminFetch();
    render(<ChatLayout />);

    const dlubalToggle = await screen.findByRole("button", { name: "Dlubal 知识库" });
    expect(dlubalToggle).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(dlubalToggle);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/status",
        expect.objectContaining({ method: "GET" }),
      );
    });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            web_search_enabled: false,
            dlubal_knowledge_enabled: true,
            rfem_mcp_enabled: false,
          }),
        }),
      );
    });
    expect(dlubalToggle).toHaveAttribute("aria-pressed", "true");
  });

  it("keeps Dlubal enablement from overwriting capability toggles made while readiness is pending", async () => {
    const mountStatusRequest = deferred<Response>();
    const enableStatusRequest = deferred<Response>();
    const statusRequests = [mountStatusRequest, enableStatusRequest];
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
        const nextRequest = statusRequests.shift();
        if (!nextRequest) {
          return Promise.resolve(jsonResponse(readyKnowledgeStatus));
        }
        return nextRequest.promise;
      }

      if (url.endsWith("/api/threads/thread-a/capabilities") && method === "PUT") {
        return Promise.resolve(jsonResponse({
          thread_id: "thread-a",
          ...JSON.parse(String(init?.body ?? "{}")),
        }));
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const dlubalToggle = await screen.findByRole("button", { name: "Dlubal 知识库" });
    const webSearchToggle = await screen.findByRole("button", { name: "联网搜索" });

    fireEvent.click(dlubalToggle);
    fireEvent.click(webSearchToggle);

    await waitFor(() => {
      expect(webSearchToggle).toHaveAttribute("aria-pressed", "true");
    });

    mountStatusRequest.resolve(jsonResponse(readyKnowledgeStatus));
    enableStatusRequest.resolve(jsonResponse(readyKnowledgeStatus));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            web_search_enabled: true,
            dlubal_knowledge_enabled: true,
            rfem_mcp_enabled: false,
          }),
        }),
      );
    });

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "用 Dlubal 知识库并联网查一下" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          web_search_enabled: true,
          dlubal_knowledge_enabled: true,
          rfem_mcp_enabled: false,
        }),
        expect.any(Object),
      );
    });
  });

  it("does not enable Dlubal when the knowledge index is unavailable", async () => {
    mockAdminFetch({
      status: "no_index",
      enabled_source_count: 1,
      indexed_source_count: 0,
      chunk_count: 0,
      last_indexed_at: null,
      latest_job: null,
      error: "需要重建索引",
    });
    render(<ChatLayout />);

    const dlubalToggle = await screen.findByRole("button", { name: "Dlubal 知识库" });
    fireEvent.click(dlubalToggle);

    expect(await screen.findByRole("alert")).toHaveTextContent("索引不可用");
    expect(dlubalToggle).toHaveAttribute("aria-pressed", "false");
  });

  it("disables persisted Dlubal capability when mount-time knowledge status is unavailable", async () => {
    window.localStorage.setItem(
      "opendesign.thread.capabilities.thread-a",
      JSON.stringify({
        web_search_enabled: false,
        dlubal_knowledge_enabled: true,
        rfem_mcp_enabled: false,
      }),
    );
    mockAdminFetch({
      status: "no_index",
      enabled_source_count: 1,
      indexed_source_count: 0,
      chunk_count: 0,
      last_indexed_at: null,
      latest_job: null,
      error: "需要重建索引",
    });

    render(<ChatLayout />);

    const dlubalToggle = await screen.findByRole("button", { name: "Dlubal 知识库" });
    await waitFor(() => {
      expect(dlubalToggle).toHaveAttribute("aria-pressed", "false");
    });
    expect(dlubalToggle).toHaveTextContent("索引不可用");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "检查一下模型" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          dlubal_knowledge_enabled: false,
        }),
        expect.any(Object),
      );
    });
  });
});



