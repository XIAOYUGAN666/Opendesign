import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ChatLayout } from "../components/ChatLayout";
import AdminPage from "../features/admin/pages/AdminPage";
import KnowledgeAdminPage from "../features/admin/pages/KnowledgeAdminPage";
import McpAdminPage from "../features/admin/pages/McpAdminPage";

type MockToolCall = {
  name: string;
  callId: string;
  namespace: string[];
  input: unknown;
  output: Promise<unknown>;
  status: Promise<"running" | "finished" | "error">;
  error: Promise<string | undefined>;
};

type MockInterrupt = {
  id?: string;
  namespace?: string[];
  value?: {
    kind?: string;
    tool_name?: string;
    risk_level?: string;
    args?: Record<string, unknown>;
    message?: string;
  };
};

type MockStreamValues = {
  messages: unknown[];
  agent_todos?: Array<{ content: string; status: string }>;
  agent_tasks?: Array<{
    id: string;
    subject: string;
    description?: string;
    status: string;
    owner?: string | null;
    blocked_by?: string[];
    created_at?: string;
    updated_at?: string;
  }>;
};

Object.defineProperty(HTMLElement.prototype, "scrollTo", {
  configurable: true,
  value: vi.fn(),
});

const streamMocks = vi.hoisted(() => {
  const threadsSearch = vi.fn().mockResolvedValue([]);
  const cancel = vi.fn();
  const respond = vi.fn();
  const submit = vi.fn();
  const stop = vi.fn();
  return {
    respond,
    submit,
    threadsSearch,
    cancel,
    stop,
    stream: {
      messages: [],
      toolCalls: [] as MockToolCall[],
      interrupts: [] as MockInterrupt[],
      interrupt: undefined as MockInterrupt | undefined,
      values: { messages: [] } as MockStreamValues,
      isLoading: false,
      error: null,
      threadId: "thread-a",
      client: {
        threads: { search: threadsSearch },
        runs: { cancel },
      },
      respond,
      submit,
      stop,
    },
  };
});

const submitMock = streamMocks.submit;
const respondMock = streamMocks.respond;

vi.mock("@langchain/react", () => ({
  useStream: () => streamMocks.stream,
}));

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  streamMocks.stream.toolCalls = [];
  streamMocks.stream.interrupt = undefined;
  streamMocks.stream.interrupts = [];
  streamMocks.stream.messages = [];
  streamMocks.stream.values = { messages: [] };
  streamMocks.stream.isLoading = false;
  streamMocks.stream.error = null;
  submitMock.mockClear();
  respondMock.mockClear();
  streamMocks.threadsSearch.mockClear();
  streamMocks.threadsSearch.mockResolvedValue([]);
  streamMocks.cancel.mockClear();
  streamMocks.stop.mockClear();
  vi.unstubAllGlobals();
});

function jsonResponse(body: unknown) {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as Response;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

function assembledToolCall(options: {
  name: string;
  callId: string;
  input: unknown;
  output?: unknown;
  status?: "running" | "finished" | "error";
  error?: string;
}): MockToolCall {
  return {
    name: options.name,
    callId: options.callId,
    namespace: [],
    input: options.input,
    output: Promise.resolve(options.output),
    status: Promise.resolve(options.status ?? "finished"),
    error: Promise.resolve(options.error),
  };
}

const readyKnowledgeStatus = {
  status: "ready",
  enabled_source_count: 1,
  indexed_source_count: 1,
  chunk_count: 12,
  last_indexed_at: "2026-05-28T08:30:00Z",
  latest_job: { id: "rebuild-0", status: "completed", progress: 1 },
  error: null,
};

function mockAdminFetch(
  knowledgeStatus: Record<string, unknown> | Record<string, unknown>[] = readyKnowledgeStatus,
  threadCapabilities = {
    web_search_enabled: false,
    dlubal_knowledge_enabled: false,
    rfem_mcp_enabled: false,
  },
) {
  const knowledgeStatusQueue = Array.isArray(knowledgeStatus) ? [...knowledgeStatus] : [knowledgeStatus];
  let knowledgeStatusIndex = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";

    if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
      const nextStatus =
        knowledgeStatusQueue[Math.min(knowledgeStatusIndex, knowledgeStatusQueue.length - 1)];
      knowledgeStatusIndex += 1;
      return jsonResponse(nextStatus);
    }

    if (url.endsWith("/api/threads/thread-a/capabilities") && method === "GET") {
      return jsonResponse({
        thread_id: "thread-a",
        ...threadCapabilities,
      });
    }

    if (url.endsWith("/api/threads/thread-a/capabilities") && method === "PUT") {
      return jsonResponse({
        thread_id: "thread-a",
        web_search_enabled: false,
        dlubal_knowledge_enabled: true,
        rfem_mcp_enabled: false,
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources/scan") && method === "POST") {
      return jsonResponse({
        root: "D:\\AI\\Dlubal\\知识库合集",
        summary: { pdf: 1, url: 1 },
        items: [
          {
            id: "pdf-1",
            type: "pdf",
            title: "RFEM6用户手册",
            category: "软件使用手册",
            path_or_url: "D:\\AI\\Dlubal\\知识库合集\\RFEM6用户手册.pdf",
            enabled: true,
            status: "discovered",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources/import") && method === "POST") {
      return jsonResponse({
        summary: { pdf: 1, url: 1 },
        items: [
          {
            id: "provided-pdf-1",
            type: "pdf",
            title: "用户提供-RFEM案例",
            category: "项目资料",
            path_or_url: "D:\\projects\\用户提供-RFEM案例.pdf",
            enabled: true,
            status: "provided",
          },
          {
            id: "provided-url-1",
            type: "url",
            title: "docs.dlubal.com/project-note",
            category: "项目资料",
            path_or_url: "https://docs.dlubal.com/project-note",
            enabled: true,
            status: "provided",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/index/rebuild") && method === "POST") {
      return jsonResponse({
        job: {
          id: "rebuild-1",
          mode: "rebuild",
          status: "queued",
          progress: 0,
          started_at: "2026-05-27T00:00:00Z",
        },
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources")) {
      return jsonResponse({
        items: [
          {
            id: "pdf-1",
            type: "pdf",
            title: "RFEM6用户手册",
            category: "软件使用手册",
            path_or_url: "D:\\AI\\Dlubal\\知识库合集\\RFEM6用户手册.pdf",
            enabled: true,
            status: "discovered",
          },
          {
            id: "url-1",
            type: "url",
            title: "Dlubal公众号文章 #1",
            category: "公众号文章等网页链接",
            path_or_url: "https://mp.weixin.qq.com/s/example-a",
            enabled: true,
            status: "registered",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/index-jobs")) {
      return jsonResponse({
        items: [
          {
            id: "rebuild-0",
            mode: "rebuild",
            status: "completed",
            progress: 1,
            started_at: "2026-05-26T12:00:00Z",
            finished_at: "2026-05-26T12:03:00Z",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/mcp/rfem")) {
      return jsonResponse({
        name: "rfem",
        transport: "http",
        url: "http://127.0.0.1:8000/mcp",
        enabled: true,
        timeout_seconds: 20,
        retries: 2,
      });
    }

    if (url.endsWith("/api/admin/mcp/tools")) {
      return jsonResponse({
        items: [
          {
            server: "rfem",
            tool_name: "rfem_get_model_info",
            risk_level: "read",
            requires_confirmation: false,
            enabled: true,
          },
          {
            server: "rfem",
            tool_name: "rfem_create_member_load",
            risk_level: "high",
            requires_confirmation: true,
            enabled: true,
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/mcp/audit")) {
      return jsonResponse({ items: [] });
    }

    throw new Error(`Unexpected request: ${method} ${url}`);
  });

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Dlubal and RFEM UI", () => {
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

  it("renders operational run events inside the conversation instead of an inspector sidebar", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    expect(await screen.findByLabelText("Session controls")).toBeInTheDocument();
    expect(screen.getByLabelText("Conversation workspace")).toBeInTheDocument();
    expect(screen.queryByLabelText("Run inspector")).not.toBeInTheDocument();
    expect(screen.queryByText("Tool Timeline")).not.toBeInTheDocument();
    expect(screen.getByText("Workbench")).toBeInTheDocument();

    const conversation = screen.getByTestId("conversation-message-list");
    expect(screen.getByTestId("conversation-canvas")).toBeInTheDocument();
    expect(screen.getByTestId("composer-shell")).toBeInTheDocument();
    const runEvents = within(conversation).getByTestId("conversation-run-events");
    expect(within(runEvents).getByText("运行状态")).toBeInTheDocument();
    expect(within(runEvents).getByText("流式生成中")).toBeInTheDocument();
  });

  it("does not keep the empty welcome panel visible while the first run is streaming", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const canvas = screen.getByTestId("conversation-canvas");
    expect(within(conversation).getByTestId("conversation-run-events")).toBeInTheDocument();
    expect(within(canvas).queryByRole("heading", { name: "OpenDesign Agent" })).not.toBeInTheDocument();
  });

  it("renders current @langchain/react assembled tool calls with input and resolved output", async () => {
    streamMocks.stream.toolCalls = [
      {
        name: "get_weather",
        callId: "tool-call-weather-1",
        namespace: [],
        input: { city: "南京" },
        output: Promise.resolve({ temperature: "28°C", condition: "晴 / 多云" }),
        status: Promise.resolve("finished"),
        error: Promise.resolve(undefined),
      },
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("get_weather")).toBeInTheDocument();
    expect(within(conversation).getByText(/南京/)).toBeInTheDocument();

    await waitFor(() => {
      expect(within(conversation).getByText(/28°C/)).toBeInTheDocument();
      expect(within(conversation).getByText(/晴 \/ 多云/)).toBeInTheDocument();
      expect(within(conversation).getByText("完成")).toBeInTheDocument();
    });
  });

  it("summarizes Tavily assembled tool calls without showing raw JSON by default", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-tavily-1",
        input: { query: "南京 当前天气 2026" },
        output: {
          query: "南京 当前天气 2026",
          results: [
            {
              title: "南京天气预报",
              url: "https://example.com/nanjing-weather",
              content: "南京今日多云，气温约 24-29°C。",
              raw_content: null,
            },
          ],
        },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("南京 当前天气 2026")).toBeInTheDocument();
    await waitFor(() => {
      expect(within(conversation).getByText("南京天气预报")).toBeInTheDocument();
      expect(within(conversation).getByText("https://example.com/nanjing-weather")).toBeInTheDocument();
      expect(within(conversation).getByText(/24-29°C/)).toBeInTheDocument();
    });
    expect(within(conversation).queryByText(/raw_content/)).not.toBeInTheDocument();
    expect(within(conversation).getByText("原始数据")).toBeInTheDocument();
  });

  it("shows tool content from AI tool_calls and ToolMessage fallback when stream.toolCalls is empty", async () => {
    streamMocks.stream.messages = [
      {
        id: "ai-tool-call-1",
        type: "ai",
        content: "",
        tool_calls: [
          {
            id: "tool-call-search-1",
            name: "web_search",
            args: { query: "南京天气" },
          },
        ],
      },
      {
        id: "tool-result-1",
        type: "tool",
        tool_call_id: "tool-call-search-1",
        content: JSON.stringify({ status: "ready", summary: "南京晴到多云，约 28°C。" }),
      },
    ] as never;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("web_search")).toBeInTheDocument();
    expect(within(conversation).getByText(/南京天气/)).toBeInTheDocument();
    expect(within(conversation).getByText(/南京晴到多云/)).toBeInTheDocument();
    expect(within(conversation).queryByTestId("empty-assistant-message")).not.toBeInTheDocument();
  });

  it("shows the current agent plan from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_todos: [
        { content: "Read s05 TodoWrite", status: "completed" },
        { content: "Implement planning tool", status: "in_progress" },
        { content: "Run verification", status: "pending" },
      ],
    };

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const plan = within(conversation).getByTestId("agent-todo-list");
    expect(within(plan).getByText("Current Plan")).toBeInTheDocument();
    expect(within(plan).getByText("Read s05 TodoWrite")).toBeInTheDocument();
    expect(within(plan).getByText("completed")).toBeInTheDocument();
    expect(within(plan).getByText("Implement planning tool")).toBeInTheDocument();
    expect(within(plan).getByText("in progress")).toBeInTheDocument();
    expect(within(plan).getByText("Run verification")).toBeInTheDocument();
    expect(within(plan).getByText("pending")).toBeInTheDocument();
  });

  it("renders the persistent task board from graph state values", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_tasks: [
        {
          id: "task_design",
          subject: "Design task board shell",
          description: "Right-side collapsible panel",
          status: "in_progress",
          owner: "codex",
          blocked_by: [],
          updated_at: "2026-06-03T03:00:00Z",
        },
        {
          id: "task_verify",
          subject: "Run UI regression",
          status: "pending",
          owner: null,
          blocked_by: ["task_design"],
          updated_at: "2026-06-03T03:10:00Z",
        },
        {
          id: "task_docs",
          subject: "Document task board behavior",
          status: "completed",
          owner: "docs",
          blocked_by: [],
          updated_at: "2026-06-03T03:20:00Z",
        },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Persistent task board");
    expect(within(board).getByText("任务看板")).toBeInTheDocument();
    expect(within(board).getByText("Design task board shell")).toBeInTheDocument();
    expect(within(board).getByText("codex")).toBeInTheDocument();
    expect(within(board).getByText("Run UI regression")).toBeInTheDocument();
    expect(within(board).getAllByText("阻塞").length).toBeGreaterThan(0);
    expect(within(board).getByText("task_design")).toBeInTheDocument();
    expect(within(board).getByText("Document task board behavior")).toBeInTheDocument();
    expect(within(board).getByText("3 tasks")).toBeInTheDocument();
  });

  it("collapses and expands the persistent task board", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_tasks: [
        {
          id: "task_design",
          subject: "Design task board shell",
          status: "pending",
          owner: null,
          blocked_by: [],
        },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Persistent task board");
    fireEvent.click(within(board).getByRole("button", { name: "折叠任务看板" }));

    expect(within(board).queryByTestId("task-board-content")).not.toBeInTheDocument();
    expect(within(board).getByRole("button", { name: "展开任务看板" })).toBeInTheDocument();

    fireEvent.click(within(board).getByRole("button", { name: "展开任务看板" }));
    expect(within(board).getByTestId("task-board-content")).toBeInTheDocument();
    expect(within(board).getByText("Design task board shell")).toBeInTheDocument();
  });

  it("filters and searches persistent tasks without mutating graph state", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_tasks: [
        {
          id: "task_design",
          subject: "Design task board shell",
          status: "completed",
          owner: "codex",
          blocked_by: [],
        },
        {
          id: "task_verify",
          subject: "Run UI regression",
          status: "pending",
          owner: null,
          blocked_by: ["task_design_missing"],
        },
        {
          id: "task_docs",
          subject: "Document task board behavior",
          status: "pending",
          owner: "docs",
          blocked_by: [],
        },
      ],
    };

    render(<ChatLayout />);

    const board = await screen.findByLabelText("Persistent task board");
    fireEvent.click(within(board).getByRole("button", { name: "阻塞" }));
    expect(within(board).getByText("Run UI regression")).toBeInTheDocument();
    expect(within(board).queryByText("Document task board behavior")).not.toBeInTheDocument();

    fireEvent.click(within(board).getByRole("button", { name: "全部" }));
    fireEvent.change(within(board).getByPlaceholderText("搜索任务"), {
      target: { value: "docs" },
    });
    expect(within(board).getByText("Document task board behavior")).toBeInTheDocument();
    expect(within(board).queryByText("Run UI regression")).not.toBeInTheDocument();
  });

  it("formats Dlubal knowledge tool results inside the conversation", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        callId: "tool-call-dlubal-1",
        name: "search_dlubal_knowledge",
        input: { query: "RFEM 6 荷载组合", k: 5 },
        output: {
          status: "ready",
          query: "RFEM 6 荷载组合",
          hits: [{ citation: "RFEM6用户手册.pdf p.12", title: "RFEM6用户手册" }],
          error: null,
        },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const summary = within(conversation).getByTestId("dlubal-tool-summary");
    expect(within(conversation).getByText("RFEM 6 荷载组合")).toBeInTheDocument();
    expect(within(summary).getByText("ready")).toBeInTheDocument();
    expect(within(conversation).getByText("RFEM6用户手册.pdf p.12")).toBeInTheDocument();
  });

  it("formats Dlubal knowledge tool errors inside the conversation", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        callId: "tool-call-dlubal-error-1",
        name: "search_dlubal_knowledge",
        input: { query: "RFEM 不存在概念", k: 5 },
        output: {
          status: "no_hits",
          query: "RFEM 不存在概念",
          hits: [],
          error: "Dlubal 知识库没有检索到相关片段。",
        },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("RFEM 不存在概念")).toBeInTheDocument();
    expect(within(conversation).getByText("no_hits")).toBeInTheDocument();
    expect(within(conversation).getByText("Dlubal 知识库没有检索到相关片段。")).toBeInTheDocument();
  });

  it("formats Dlubal knowledge no-index errors inside the conversation", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        callId: "tool-call-dlubal-no-index-1",
        name: "search_dlubal_knowledge",
        input: { query: "RFEM 6 荷载组合", k: 5 },
        output: {
          status: "no_index",
          query: "RFEM 6 荷载组合",
          hits: [],
          error: "未找到可用的 Dlubal 知识索引，请先构建 Chroma 向量索引。",
        },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("RFEM 6 荷载组合")).toBeInTheDocument();
    expect(within(conversation).getByText("no_index")).toBeInTheDocument();
    expect(
      within(conversation).getByText("未找到可用的 Dlubal 知识索引，请先构建 Chroma 向量索引。"),
    ).toBeInTheDocument();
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

  it("submits edited RFEM approval args from the interrupt card", async () => {
    streamMocks.stream.interrupt = {
      id: "interrupt-rfem-1",
      namespace: ["tools"],
      value: {
        kind: "rfem_tool_approval",
        tool_name: "rfem_create_member_load",
        risk_level: "high",
        args: { member_id: 7, force: 9 },
        message: "RFEM 高风险工具调用需要用户确认。",
      },
    };

    render(<ChatLayout />);

    const approvalCard = await screen.findByTestId("rfem-approval-card");
    fireEvent.change(within(approvalCard).getByLabelText("编辑参数"), {
      target: { value: JSON.stringify({ member_id: 8, force: 12.5 }, null, 2) },
    });
    fireEvent.click(within(approvalCard).getByRole("button", { name: "编辑后批准" }));

    await waitFor(() => {
      expect(respondMock).toHaveBeenCalledWith(
        { type: "edit", args: { member_id: 8, force: 12.5 } },
        { interruptId: "interrupt-rfem-1", namespace: ["tools"] },
      );
    });
  });

  it("shows the lightweight admin entry page", () => {
    render(<AdminPage />);

    expect(screen.getByRole("heading", { name: "管理员" })).toBeInTheDocument();
    expect(screen.getByText("System health")).toBeInTheDocument();
    expect(screen.getByText("Agent Server")).toBeInTheDocument();
    expect(screen.getByText("Knowledge Index")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "知识库" })).toHaveAttribute("href", "/admin/knowledge");
    expect(screen.getByRole("link", { name: "MCP" })).toHaveAttribute("href", "/admin/mcp");
  });

  it("loads only knowledge and indexing areas on the knowledge page", async () => {
    render(<KnowledgeAdminPage />);

    expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "知识来源" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "索引任务" })).toBeInTheDocument();
    expect(screen.getByText("Chunks")).toBeInTheDocument();
    expect(screen.getByText("Updated")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "RFEM MCP" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "工具策略与审计" })).toBeNull();

    expect(await screen.findByText("RFEM6用户手册")).toBeInTheDocument();
    expect(screen.getByText("Dlubal公众号文章 #1")).toBeInTheDocument();
    expect(screen.getByText("rebuild-0")).toBeInTheDocument();
  });

  it("shows global knowledge status on the admin knowledge page", async () => {
    render(<KnowledgeAdminPage />);

    expect(await screen.findByText("索引状态")).toBeInTheDocument();
    expect(screen.getByText("ready / 12 chunks")).toBeInTheDocument();
  });

  it("keeps sources and jobs visible when global knowledge status fails", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
        throw new Error("status unavailable");
      }

      if (url.endsWith("/api/admin/knowledge/sources")) {
        return jsonResponse({
          items: [
            {
              id: "pdf-1",
              type: "pdf",
              title: "RFEM6用户手册",
              category: "软件使用手册",
              path_or_url: "D:\\AI\\Dlubal\\知识库合集\\RFEM6用户手册.pdf",
              enabled: true,
              status: "discovered",
            },
          ],
        });
      }

      if (url.endsWith("/api/admin/knowledge/index-jobs")) {
        return jsonResponse({
          items: [
            {
              id: "rebuild-0",
              mode: "rebuild",
              status: "completed",
              progress: 1,
              started_at: "2026-05-26T12:00:00Z",
              finished_at: "2026-05-26T12:03:00Z",
            },
          ],
        });
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<KnowledgeAdminPage />);

    expect(await screen.findByText("RFEM6用户手册")).toBeInTheDocument();
    expect(screen.getByText("rebuild-0")).toBeInTheDocument();
    expect(screen.getByText("未知")).toBeInTheDocument();
    expect(screen.getByText("索引状态暂时不可用")).toBeInTheDocument();
  });

  it("loads only RFEM MCP, policies, and audit areas on the MCP page", async () => {
    render(<McpAdminPage />);

    expect(screen.getByRole("heading", { name: "MCP" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "RFEM MCP" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "工具策略与审计" })).toBeInTheDocument();
    expect(screen.getByText("Risk policy")).toBeInTheDocument();
    expect(screen.getByText("Audit trail")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "知识来源" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "索引任务" })).toBeNull();

    expect(await screen.findByText("http://127.0.0.1:8000/mcp")).toBeInTheDocument();
    expect(screen.getByText("rfem_create_member_load")).toBeInTheDocument();
    expect(screen.getByText("暂无审计记录")).toBeInTheDocument();
  });

  it("triggers source scan and index rebuild actions", async () => {
    const fetchMock = mockAdminFetch([
      readyKnowledgeStatus,
      readyKnowledgeStatus,
      { ...readyKnowledgeStatus, status: "indexing", latest_job: { id: "rebuild-1", status: "queued", progress: 0 } },
    ]);
    render(<KnowledgeAdminPage />);

    fireEvent.click(await screen.findByRole("button", { name: "扫描来源" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/sources/scan",
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(await screen.findByText("D:\\AI\\Dlubal\\知识库合集")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "重建索引" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/index/rebuild",
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(await screen.findByText("rebuild-1")).toBeInTheDocument();
    expect(screen.getByText("indexing / 12 chunks")).toBeInTheDocument();
  });

  it("imports admin-provided knowledge sources", async () => {
    const fetchMock = mockAdminFetch();
    render(<KnowledgeAdminPage />);

    fireEvent.change(await screen.findByLabelText("资料来源"), {
      target: {
        value: "D:\\projects\\用户提供-RFEM案例.pdf\nhttps://docs.dlubal.com/project-note",
      },
    });
    fireEvent.change(screen.getByLabelText("分类"), {
      target: { value: "项目资料" },
    });
    fireEvent.click(screen.getByRole("button", { name: "添加来源" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/sources/import",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            sources: ["D:\\projects\\用户提供-RFEM案例.pdf", "https://docs.dlubal.com/project-note"],
            category: "项目资料",
          }),
        }),
      );
    });
    expect(await screen.findByText("用户提供-RFEM案例")).toBeInTheDocument();
    expect(screen.getByText("docs.dlubal.com/project-note")).toBeInTheDocument();
  });
});
