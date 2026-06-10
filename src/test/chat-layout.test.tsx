import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  deferred,
  defaultModelCatalog,
  jsonResponse,
  mockAttachmentCapabilityModels,
  mockAttachmentCapabilities,
  mockAdminFetch,
  readyKnowledgeStatus,
  streamMocks,
  submitMock,
} from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";
import { fetchModelCatalog, saveThreadModelSelection } from "../features/admin/api";

describe("Chat layout", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("fetches the available model catalog from the admin API", async () => {
    const fetchMock = mockAdminFetch();

    const catalog = await fetchModelCatalog();

    expect(catalog.providers.map((provider) => provider.id)).toEqual(["openai", "deepseek"]);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/api/models",
      expect.objectContaining({ method: "GET" }),
    );
  });

  it("saves thread model selection through the admin API", async () => {
    const fetchMock = mockAdminFetch();

    const selection = await saveThreadModelSelection("thread-a", {
      mode: "manual",
      model_id: "deepseek:deepseek-v4-pro",
    });

    expect(selection).toEqual({
      mode: "manual",
      model_id: "deepseek:deepseek-v4-pro",
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/api/threads/thread-a/model-selection",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          mode: "manual",
          model_id: "deepseek:deepseek-v4-pro",
        }),
      }),
    );
  });

  async function openToolsMenu() {
    const toolsButton = await screen.findByRole("button", { name: "打开工具菜单" });
    fireEvent.click(toolsButton);
    return screen.getByRole("menu", { name: "工具菜单" });
  }

  async function attachmentInput(): Promise<HTMLInputElement> {
    return screen.findByLabelText("添加附件", { selector: "input" }) as Promise<HTMLInputElement>;
  }

  it("shows the three confirmed tools inside the composer tools menu", async () => {
    render(<ChatLayout />);

    expect(screen.getByRole("textbox", { name: "消息输入" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "语音输入" })).not.toBeInTheDocument();

    const toolsButton = await screen.findByRole("button", { name: "打开工具菜单" });
    expect(toolsButton).toHaveAttribute("aria-haspopup", "menu");
    expect(toolsButton).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(toolsButton);

    const menu = screen.getByRole("menu", { name: "工具菜单" });
    expect(toolsButton).toHaveAttribute("aria-expanded", "true");
    expect(within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ })).toBeInTheDocument();
    expect(within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ })).toBeInTheDocument();
    expect(within(menu).getByRole("menuitem", { name: /连接器/ })).toHaveAttribute("href", "/connectors");
    expect(within(menu).queryByText("Create an image")).not.toBeInTheDocument();
    expect(within(menu).queryByText("Run deep research")).not.toBeInTheDocument();
    expect(within(menu).queryByText("Think longer")).not.toBeInTheDocument();
  });

  it("provides mobile entry points for session history and task board", async () => {
    render(<ChatLayout />);

    expect(await screen.findByRole("button", { name: "打开会话栏" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "折叠任务看板" })).toBeInTheDocument();
  });

  it("shows the desktop sidebar by default and collapses it from the header", async () => {
    render(<ChatLayout />);

    const shell = await screen.findByLabelText("OpenDesign chat");
    expect(shell).toHaveClass("is-sidebar-expanded");
    expect(screen.getByLabelText("会话侧边栏")).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: "隐藏会话栏" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(toggle);

    expect(shell).toHaveClass("is-sidebar-collapsed");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "显示会话栏" })).toBeInTheDocument();
  });

  it("opens and closes the mobile sidebar drawer from header controls", async () => {
    render(<ChatLayout />);

    const shell = await screen.findByLabelText("OpenDesign chat");
    expect(shell).not.toHaveClass("is-mobile-sidebar-open");

    fireEvent.click(screen.getByRole("button", { name: "打开会话栏" }));
    expect(shell).toHaveClass("is-mobile-sidebar-open");

    fireEvent.click(screen.getByRole("button", { name: "关闭会话栏" }));
    expect(shell).not.toHaveClass("is-mobile-sidebar-open");
  });

  it("renders the available provider model selector", async () => {
    render(<ChatLayout />);

    const selector = await screen.findByRole("button", { name: /模型选择/ });
    expect(selector).toHaveTextContent("自动路由");

    fireEvent.click(selector);

    const dialog = await screen.findByRole("dialog", { name: "选择模型" });
    expect(within(dialog).getByRole("group", { name: "OpenAI" })).toBeInTheDocument();
    expect(within(dialog).getByRole("group", { name: "DeepSeek" })).toBeInTheDocument();
    expect(within(dialog).getByRole("option", { name: /GPT-5.5/ })).toBeInTheDocument();
    expect(within(dialog).queryByText("Claude")).not.toBeInTheDocument();
  });

  it("submits the selected model with the message payload", async () => {
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
    const dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("DeepSeek V4 Pro");
    });

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "使用手动模型回答" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "使用手动模型回答" }],
          model_selection: {
            mode: "manual",
            model_id: "deepseek:deepseek-v4-pro",
          },
        }),
        expect.any(Object),
      );
    });
  });

  it("persists model selection immediately for the active thread", async () => {
    const fetchMock = mockAdminFetch();
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
    const dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/api/threads/thread-a/model-selection"),
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            mode: "manual",
            model_id: "deepseek:deepseek-v4-pro",
          }),
        }),
      );
    });
  });

  it("does not let a stale model selection save overwrite the latest selection", async () => {
    const staleSave = deferred<Response>();
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
        return Promise.resolve(jsonResponse(readyKnowledgeStatus));
      }

      if (url.endsWith("/api/models") && method === "GET") {
        return Promise.resolve(jsonResponse(defaultModelCatalog));
      }

      if (url.endsWith("/api/threads/thread-a/capabilities") && method === "GET") {
        return Promise.resolve(jsonResponse({
          thread_id: "thread-a",
          web_search_enabled: false,
          dlubal_knowledge_enabled: false,
        }));
      }

      if (url.endsWith("/api/threads/thread-a/model-selection") && method === "POST") {
        const selection = JSON.parse(String(init?.body ?? "{}"));
        if (selection.model_id === "deepseek:deepseek-v4-pro") {
          return staleSave.promise;
        }
        return Promise.resolve(jsonResponse({
          thread_id: "thread-a",
          model_selection: selection,
        }));
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
    let dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("DeepSeek V4 Pro");
    });

    fireEvent.click(screen.getByRole("button", { name: /模型选择/ }));
    dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /GPT-5.5/ }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("GPT-5.5");
    });

    await act(async () => {
      staleSave.resolve(jsonResponse({
        thread_id: "thread-a",
        model_selection: {
          mode: "manual",
          model_id: "deepseek:deepseek-v4-pro",
        },
      }));
      await staleSave.promise;
    });

    expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("GPT-5.5");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "使用最新模型回答" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "使用最新模型回答" }],
          model_selection: {
            mode: "manual",
            model_id: "openai:gpt-5.5",
          },
        }),
        expect.any(Object),
      );
    });
  });

  it("disables model selector while streaming", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    expect(await screen.findByRole("button", { name: /模型选择/ })).toBeDisabled();
  });

  it("disables sending when no provider model is available", async () => {
    mockAdminFetch(
      readyKnowledgeStatus,
      {
        web_search_enabled: false,
        dlubal_knowledge_enabled: false,
      },
      {
        defaultSelection: null,
        providers: [],
        emptyReason: "missing_provider_credentials",
      },
    );

    render(<ChatLayout />);

    expect(await screen.findByRole("button", { name: /模型选择/ })).toHaveTextContent("未配置模型");
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "这条消息不应该发送" },
    });

    const sendButton = screen.getByTestId("conversation-send");
    expect(sendButton).toBeDisabled();
    expect(sendButton).toHaveAttribute("aria-label", "未配置模型");
    expect(submitMock).not.toHaveBeenCalled();
  });

  it("renders a minimal empty-state greeting without quick tasks", async () => {
    render(<ChatLayout />);

    const canvas = await screen.findByTestId("conversation-canvas");
    expect(within(canvas).getByRole("heading", { name: "你好!" })).toBeInTheDocument();
    expect(within(canvas).getByText("今天我能帮你什么?")).toBeInTheDocument();
    expect(within(canvas).queryByTestId("assistant-empty-logo")).not.toBeInTheDocument();
    expect(within(canvas).queryByRole("heading", { name: "OpenDesign Agent" })).not.toBeInTheDocument();
    expect(within(canvas).queryByText("工程分析、设计推演和技术问答。")).not.toBeInTheDocument();
    expect(within(canvas).queryByRole("button", { name: "分析当前项目结构" })).not.toBeInTheDocument();
    expect(within(canvas).queryByRole("button", { name: "审查前端页面" })).not.toBeInTheDocument();
    expect(within(canvas).queryByRole("button", { name: "制定实现计划" })).not.toBeInTheDocument();
  });

  it("does not keep the empty welcome panel visible while the first run is streaming", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const canvas = screen.getByTestId("conversation-canvas");
    expect(within(conversation).getByTestId("conversation-run-events")).toBeInTheDocument();
    expect(within(canvas).queryByRole("heading", { name: "OpenDesign Agent" })).not.toBeInTheDocument();
  });

  it("does not auto-scroll when the user is reading earlier messages", async () => {
    const scrollToMock = HTMLElement.prototype.scrollTo as unknown as ReturnType<typeof vi.fn>;
    scrollToMock.mockClear();
    const scrollHeightSpy = vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(1200);
    const clientHeightSpy = vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(400);
    const scrollTopSpy = vi.spyOn(HTMLElement.prototype, "scrollTop", "get").mockReturnValue(0);
    streamMocks.stream.messages = [
      { id: "ai-older", type: "ai", content: "这是一段较早的回复。" },
    ] as never;

    try {
      render(<ChatLayout />);

      await screen.findByText("这是一段较早的回复。");
      expect(scrollToMock).not.toHaveBeenCalled();
    } finally {
      scrollHeightSpy.mockRestore();
      clientHeightSpy.mockRestore();
      scrollTopSpy.mockRestore();
    }
  });

  it("renders user messages as plain text and assistant messages as Markdown", async () => {
    streamMocks.stream.messages = [
      { id: "human-md", type: "human", content: "# title\nsecond line" },
      { id: "ai-md", type: "ai", content: "# title" },
    ] as never;

    render(<ChatLayout />);

    const rows = await screen.findAllByTestId("conversation-message-item");
    expect(rows).toHaveLength(2);

    expect(within(rows[0]).queryByRole("heading", { name: "title" })).not.toBeInTheDocument();
    expect(rows[0]).toHaveTextContent("# title");
    expect(rows[0].textContent).toContain("second line");

    expect(within(rows[1]).getByRole("heading", { name: "title" })).toBeInTheDocument();
  });

  it("renders user messages as right-aligned light bubbles", async () => {
    streamMocks.stream.messages = [
      { id: "human-one", type: "human", content: "请解释 useEffect" },
    ] as never;

    render(<ChatLayout />);

    const row = await screen.findByTestId("conversation-message-item");
    expect(row).toHaveClass("is-user");
    expect(row).toHaveClass("is-chatgpt-bubble-row");
    expect(within(row).getByTestId("user-message-bubble")).toHaveTextContent("请解释 useEffect");
  });

  it("renders assistant messages in reading mode without a card wrapper", async () => {
    streamMocks.stream.messages = [
      { id: "ai-one", type: "ai", content: "## 解释\n\nReact 会在渲染后运行 effect。" },
    ] as never;

    render(<ChatLayout />);

    const row = await screen.findByTestId("conversation-message-item");
    expect(row).toHaveClass("is-assistant");
    expect(row).toHaveClass("is-reading-mode-row");
    expect(within(row).getByTestId("assistant-message-logo")).toBeInTheDocument();
    expect(within(row).queryByText("OD")).toBeNull();
    expect(within(row).getByRole("heading", { name: "解释" })).toBeInTheDocument();
    expect(within(row).queryByTestId("user-message-bubble")).not.toBeInTheDocument();
  });

  it("submits the input-area web search switch with the message", async () => {
    render(<ChatLayout />);

    const menu = await openToolsMenu();
    const webSearchToggle = within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ });
    expect(webSearchToggle).toHaveAttribute("aria-checked", "false");

    fireEvent.click(webSearchToggle);
    expect(webSearchToggle).toHaveAttribute("aria-checked", "true");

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
        }),
        expect.any(Object),
      );
    });
  });

  it("toggles web search from the tools menu and keeps the menu open for another toggle", async () => {
    render(<ChatLayout />);

    const menu = await openToolsMenu();
    const webSearchItem = within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ });

    expect(webSearchItem).toHaveAttribute("aria-checked", "false");

    fireEvent.click(webSearchItem);

    expect(screen.getByRole("menu", { name: "工具菜单" })).toBeInTheDocument();
    expect(webSearchItem).toHaveAttribute("aria-checked", "true");

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "查一下 LangChain 文档" },
    });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "查一下 LangChain 文档" }],
          web_search_enabled: true,
        }),
        expect.any(Object),
      );
    });
  });

  it("stops the active stream when the composer is submitted empty while loading", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);
    await act(async () => {
      const options = streamMocks.useStreamOptions as {
        onCreated?: (run: { run_id: string }) => void;
      };
      options.onCreated?.({ run_id: "run-a" });
    });

    const sendButton = await screen.findByTestId("conversation-send");
    expect(sendButton).toHaveAttribute("aria-label", "停止生成");
    expect(sendButton).not.toBeDisabled();

    fireEvent.click(sendButton);

    await waitFor(() => {
      expect(streamMocks.cancel).toHaveBeenCalledWith(
        "thread-a",
        "run-a",
        false,
        "interrupt",
      );
      expect(streamMocks.stop).toHaveBeenCalledTimes(1);
    });
    expect(submitMock).not.toHaveBeenCalled();
  });

  it("queues a draft submission while the current stream is loading", async () => {
    streamMocks.stream.isLoading = true;

    render(<ChatLayout />);

    fireEvent.change(await screen.findByTestId("conversation-input"), {
      target: { value: "补充：先检查当前 RFEM 模型状态" },
    });
    const sendButton = screen.getByTestId("conversation-send");
    expect(sendButton).toHaveAttribute("aria-label", "发送");
    expect(sendButton).not.toBeDisabled();

    fireEvent.click(sendButton);

    await waitFor(() => {
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          messages: [{ type: "human", content: "补充：先检查当前 RFEM 模型状态" }],
        }),
        expect.objectContaining({
          multitaskStrategy: "enqueue",
        }),
      );
    });
    expect(streamMocks.stop).not.toHaveBeenCalled();
  });

  it("uses the visible draft capabilities when submitting immediately after starting a new thread", async () => {
    window.localStorage.setItem(
      "opendesign.thread.capabilities.draft",
      JSON.stringify({
        web_search_enabled: true,
        dlubal_knowledge_enabled: false,
      }),
    );
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "新聊天" }));
    const menu = await openToolsMenu();
    const webSearchToggle = within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ });
    expect(webSearchToggle).toHaveAttribute("aria-checked", "true");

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
    });

    render(<ChatLayout />);

    const menu = await openToolsMenu();
    const dlubalToggle = within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ });

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({ method: "GET" }),
      );
    });
    await waitFor(() => {
      expect(dlubalToggle).toHaveAttribute("aria-checked", "true");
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

      if (url.endsWith("/api/models") && method === "GET") {
        return Promise.resolve(jsonResponse(defaultModelCatalog));
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const menu = await openToolsMenu();
    const webSearchToggle = within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/capabilities",
        expect.objectContaining({ method: "GET" }),
      );
    });

    fireEvent.click(webSearchToggle);
    expect(webSearchToggle).toHaveAttribute("aria-checked", "true");

    await act(async () => {
      capabilitiesRequest.resolve(jsonResponse({
        thread_id: "thread-a",
        web_search_enabled: false,
        dlubal_knowledge_enabled: false,
      }));
      await capabilitiesRequest.promise;
    });

    expect(webSearchToggle).toHaveAttribute("aria-checked", "true");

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

      if (url.endsWith("/api/models") && method === "GET") {
        return Promise.resolve(jsonResponse(defaultModelCatalog));
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const menu = await openToolsMenu();
    const dlubalToggle = within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ });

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
      }));
      await capabilitiesRequest.promise;
    });

    await waitFor(() => {
      expect(dlubalToggle).toHaveAttribute("aria-checked", "false");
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

    const menu = await openToolsMenu();
    const dlubalToggle = within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ });
    expect(dlubalToggle).toHaveAttribute("aria-checked", "false");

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
          }),
        }),
      );
    });
    expect(dlubalToggle).toHaveAttribute("aria-checked", "true");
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

      if (url.endsWith("/api/models") && method === "GET") {
        return Promise.resolve(jsonResponse(defaultModelCatalog));
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const menu = await openToolsMenu();
    const dlubalToggle = within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ });
    const webSearchToggle = within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ });

    fireEvent.click(dlubalToggle);
    fireEvent.click(webSearchToggle);

    await waitFor(() => {
      expect(webSearchToggle).toHaveAttribute("aria-checked", "true");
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

    const menu = await openToolsMenu();
    const dlubalToggle = within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ });
    fireEvent.click(dlubalToggle);

    expect(await screen.findByRole("alert")).toHaveTextContent("索引不可用");
    expect(dlubalToggle).toHaveAttribute("aria-checked", "false");
  });

  it("disables persisted Dlubal capability when mount-time knowledge status is unavailable", async () => {
    window.localStorage.setItem(
      "opendesign.thread.capabilities.thread-a",
      JSON.stringify({
        web_search_enabled: false,
        dlubal_knowledge_enabled: true,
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

    const menu = await openToolsMenu();
    const dlubalToggle = within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ });
    await waitFor(() => {
      expect(dlubalToggle).toHaveAttribute("aria-checked", "false");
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

  it("cleans up thread attachments after deleting a thread", async () => {
    const fetchMock = mockAdminFetch();
    streamMocks.threadsSearch.mockResolvedValue([
      {
        thread_id: "thread-a",
        created_at: "2026-06-09T00:00:00Z",
        updated_at: "2026-06-09T00:00:00Z",
        values: { messages: [] },
      },
    ]);
    vi.spyOn(window, "confirm").mockReturnValue(true);

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /删除会话/ }));

    await waitFor(() => {
      expect(streamMocks.threadsDelete).toHaveBeenCalledWith("thread-a");
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-a/attachments",
        expect.objectContaining({ method: "DELETE" }),
      );
    });
  });

  it("shows supported models when current model cannot handle an attachment", async () => {
    mockAttachmentCapabilities({
      supports: { image: true, pdf: false, text: true },
      supportedModels: ["openai:gpt-4.1"],
    });

    render(<ChatLayout />);

    const input = await attachmentInput();
    fireEvent.change(input, {
      target: { files: [new File([new Uint8Array([37, 80, 68, 70])], "方案.pdf", { type: "application/pdf" })] },
    });

    expect(await screen.findByRole("alert")).toHaveTextContent("openai:gpt-4.1");
    expect(submitMock).not.toHaveBeenCalled();
  });

  it("accepts attachments when the selected manual model supports them", async () => {
    const fetchMock = mockAdminFetch();
    mockAttachmentCapabilityModels([
      { name: "mock:assistant", image: true, pdf: false, text: true },
      { name: "openai:gpt-5.5", image: true, pdf: true, text: true },
    ]);

    render(<ChatLayout />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("http://127.0.0.1:2024/api/models/attachment-capabilities");
    });

    fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
    const dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /GPT-5.5/ }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("GPT-5.5");
    });

    fireEvent.change(await attachmentInput(), {
      target: { files: [new File([new Uint8Array([37, 80, 68, 70])], "方案.pdf", { type: "application/pdf" })] },
    });

    expect(await screen.findByLabelText("待发送附件")).toHaveTextContent("方案.pdf");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("rejects attachments when the selected manual model does not support them", async () => {
    const fetchMock = mockAdminFetch();
    mockAttachmentCapabilityModels([
      { name: "mock:assistant", image: true, pdf: true, text: true },
      { name: "openai:gpt-5.5", image: true, pdf: true, text: true },
      { name: "deepseek:deepseek-v4-pro", image: true, pdf: false, text: true },
    ]);

    render(<ChatLayout />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("http://127.0.0.1:2024/api/models/attachment-capabilities");
    });

    fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
    const dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("DeepSeek V4 Pro");
    });

    fireEvent.change(await attachmentInput(), {
      target: { files: [new File([new Uint8Array([37, 80, 68, 70])], "方案.pdf", { type: "application/pdf" })] },
    });

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("openai:gpt-5.5");
    expect(alert).not.toHaveTextContent("deepseek:deepseek-v4-pro");
    expect(submitMock).not.toHaveBeenCalled();
  });
});



