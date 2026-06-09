import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { assembledToolCall, mockAdminFetch, streamMocks } from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Tool timeline", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("renders current @langchain/react assembled tool calls with input and resolved output", async () => {
    streamMocks.stream.toolCalls = [
      {
        name: "tavily_search",
        callId: "tool-call-tavily-promise-1",
        namespace: [],
        input: { query: "南京 城市资讯" },
        output: Promise.resolve({ summary: "南京晴 / 多云，约 28°C。" }),
        status: Promise.resolve("finished"),
        error: Promise.resolve(undefined),
      },
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("tavily_search")).toBeInTheDocument();
    expect(within(conversation).getByLabelText("工具执行成功")).toBeInTheDocument();
    expect(within(conversation).getAllByText(/南京/).length).toBeGreaterThan(0);

    await waitFor(() => {
      expect(within(conversation).getByText(/28°C/)).toBeInTheDocument();
      expect(within(conversation).getByText(/晴 \/ 多云/)).toBeInTheDocument();
      expect(within(conversation).getByText("完成")).toBeInTheDocument();
    });
  });

  it("groups consecutive tool calls behind an accessible local ToolGroup trigger", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "search_dlubal_knowledge",
        callId: "tool-call-group-dlubal",
        input: { query: "RFEM 6 荷载组合", k: 5 },
        output: {
          status: "ready",
          query: "RFEM 6 荷载组合",
          hits: [{ citation: "RFEM6用户手册.pdf p.12" }],
          error: null,
        },
        status: "finished",
      }),
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-group-running",
        input: { query: "RFEM 6 load combinations" },
        output: undefined,
        status: "running",
      }),
      assembledToolCall({
        name: "custom_business_tool",
        callId: "tool-call-group-fallback",
        input: { account_id: "acct-1" },
        output: { status: "ok", value: 42 },
        status: "finished",
      }),
    ];

    render(<ChatLayout />);

    const group = await screen.findByTestId("local-tool-group");
    const trigger = within(group).getByRole("button", { name: /3 个工具调用/ });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(within(group).getByText("1 运行中")).toBeInTheDocument();
    expect(within(group).getByText("2 完成")).toBeInTheDocument();
    expect(within(group).getByLabelText("工具组运行中")).toBeInTheDocument();
  });

  it("collapses and expands completed local ToolGroups", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-collapse-1",
        input: { query: "南京 当前资讯" },
        output: {
          query: "南京 当前资讯",
          results: [
            {
              title: "南京天气",
              url: "https://example.com/nanjing-weather",
              content: "南京约 28°C。",
            },
          ],
        },
        status: "finished",
      }),
    ];

    render(<ChatLayout />);

    const group = await screen.findByTestId("local-tool-group");
    const trigger = within(group).getByRole("button", { name: /1 个工具调用/ });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    await waitFor(() => {
      expect(within(group).getByText(/28°C/)).toBeInTheDocument();
    });

    fireEvent.click(trigger);

    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(within(group).queryByText(/28°C/)).not.toBeInTheDocument();

    fireEvent.click(trigger);

    expect(trigger).toHaveAttribute("aria-expanded", "true");
    await waitFor(() => {
      expect(within(group).getByText(/28°C/)).toBeInTheDocument();
    });
  });

  it("renders running and error states with accessible status labels", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-tavily-running",
        input: { query: "LangChain frontend tool calling" },
        output: undefined,
        status: "running",
      }),
      assembledToolCall({
        name: "mcp__dlubal-rfem__get_object",
        callId: "tool-call-rfem-get-object-error",
        input: { no: 1, pathname: "members/member" },
        output: null,
        status: "error",
        error: "Error when trying to get object: RFEM API unavailable",
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      const running = within(conversation).getByLabelText("工具执行中");
      expect(running).toBeInTheDocument();
      expect(running).toHaveAttribute("aria-live", "polite");
      expect(within(conversation).getByLabelText("工具执行失败")).toBeInTheDocument();
      expect(
        within(conversation).getByText("Error when trying to get object: RFEM API unavailable"),
      ).toBeInTheDocument();
    });
  });

  it("shows concurrent status counts across real tool families", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "search_dlubal_knowledge",
        callId: "tool-call-dlubal-counts",
        input: { query: "RFEM 6 荷载组合", k: 5 },
        output: {
          status: "ready",
          query: "RFEM 6 荷载组合",
          hits: [{ citation: "RFEM6用户手册.pdf p.12" }],
          error: null,
        },
        status: "finished",
      }),
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-tavily-counts",
        input: { query: "LangChain tool calling frontend" },
        output: undefined,
        status: "running",
      }),
      assembledToolCall({
        name: "mcp__dlubal-rfem__get_object",
        callId: "tool-call-rfem-counts",
        input: { no: 7, pathname: "members/member" },
        output: null,
        status: "error",
        error: "Error when trying to get object: model is closed",
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      expect(within(conversation).getByText("1 运行中")).toBeInTheDocument();
      expect(within(conversation).getByText("1 完成")).toBeInTheDocument();
      expect(within(conversation).getByText("1 失败")).toBeInTheDocument();
      expect(within(conversation).getByTestId("dlubal-tool-summary")).toBeInTheDocument();
      expect(within(conversation).getByText("RFEM6用户手册.pdf p.12")).toBeInTheDocument();
      expect(
        within(conversation).getAllByText("LangChain tool calling frontend").length,
      ).toBeGreaterThan(0);
      expect(
        within(conversation).getByText("Error when trying to get object: model is closed"),
      ).toBeInTheDocument();
    });
  });

  it("summarizes Tavily assembled tool calls without showing raw JSON by default", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-tavily-1",
        input: { query: "南京 当前资讯 2026" },
        output: {
          query: "南京 当前资讯 2026",
          results: [
            {
              title: "南京城市资讯",
              url: "https://example.com/nanjing-news",
              content: "南京今日多云，气温约 24-29°C。",
              raw_content: null,
            },
          ],
        },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getAllByText("南京 当前资讯 2026").length).toBeGreaterThan(0);
    expect(within(conversation).getByText("参数摘要")).toBeInTheDocument();
    expect(within(conversation).queryByText(/"query":/)).not.toBeInTheDocument();
    await waitFor(() => {
      expect(within(conversation).getByText("南京城市资讯")).toBeInTheDocument();
      expect(
        within(conversation).getByText("https://example.com/nanjing-news"),
      ).toBeInTheDocument();
      expect(within(conversation).getByText(/24-29°C/)).toBeInTheDocument();
    });
    expect(within(conversation).queryByText(/raw_content/)).not.toBeInTheDocument();
    expect(within(conversation).getByText("原始数据")).toBeInTheDocument();
  });

  it("copies raw tool input and output from the expanded raw data panel", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "tavily_search",
        callId: "tool-call-copy-1",
        input: { query: "南京 城市资讯" },
        output: { summary: "南京约 28°C。" },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      expect(within(conversation).getByText(/28°C/)).toBeInTheDocument();
    });
    expect(within(conversation).queryByText('"city"')).not.toBeInTheDocument();
    fireEvent.click(within(conversation).getByRole("button", { name: /查看原始数据/ }));
    fireEvent.click(within(conversation).getByRole("button", { name: "复制输入" }));
    expect(within(conversation).getByText("已复制输入")).toBeInTheDocument();
    fireEvent.click(within(conversation).getByRole("button", { name: "复制输出" }));
    expect(within(conversation).getByText("已复制输出")).toBeInTheDocument();

    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("南京 城市资讯"));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("28°C"));
  });

  it("uses the generic fallback for unknown tools without dumping raw JSON by default", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "custom_business_tool",
        callId: "tool-call-custom-business",
        input: { account_id: "acct-1" },
        output: { status: "ok", value: 42 },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      expect(within(conversation).getByText("custom_business_tool")).toBeInTheDocument();
      expect(within(conversation).getByText("使用了未配置专属界面的工具。")).toBeInTheDocument();
    });
    expect(within(conversation).queryByText(/\"value\": 42/)).not.toBeInTheDocument();

    fireEvent.click(within(conversation).getByRole("button", { name: /查看原始数据/ }));

    expect(within(conversation).getByText(/\"value\": 42/)).toBeInTheDocument();
    expect(within(conversation).queryByTestId("dlubal-tool-summary")).not.toBeInTheDocument();
  });

  it("renders a generic MCP card for dynamic MCP tools", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "mcp__docs__search_docs",
        callId: "tool-call-mcp-docs-search",
        input: { query: "LangChain MCP" },
        output: { status: "ok", message: "Found 3 docs" },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      const summary = within(conversation).getByTestId("generic-mcp-tool-card");
      expect(within(summary).getByText("search_docs")).toBeInTheDocument();
      expect(within(summary).getByText("docs")).toBeInTheDocument();
      expect(within(summary).getByText("Found 3 docs")).toBeInTheDocument();
    });
    expect(within(conversation).queryByTestId("dlubal-tool-summary")).not.toBeInTheDocument();
  });

  it("summarizes MCP text block content arrays", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "mcp__docs__read_doc",
        callId: "tool-call-mcp-docs-read",
        input: { id: "doc-1" },
        output: {
          content: [{ type: "text", text: "Found beam design notes" }],
        },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      const summary = within(conversation).getByTestId("generic-mcp-tool-card");
      expect(within(summary).getByText("read_doc")).toBeInTheDocument();
      expect(within(summary).getByText("Found beam design notes")).toBeInTheDocument();
      expect(within(summary).queryByText(/"type":/)).not.toBeInTheDocument();
    });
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
    const group = within(conversation).getByTestId("local-tool-group");
    expect(within(group).getByRole("button", { name: /1 个工具调用/ })).toBeInTheDocument();
    expect(within(conversation).getByText("web_search")).toBeInTheDocument();
    expect(within(conversation).getAllByText(/南京天气/).length).toBeGreaterThan(0);
    expect(within(conversation).getByText(/南京晴到多云/)).toBeInTheDocument();
    expect(within(conversation).queryByTestId("empty-assistant-message")).not.toBeInTheDocument();
  });

  it("counts message-grouped tool calls in the run status header", async () => {
    streamMocks.stream.values = {
      messages: [],
      agent_todos: [{ content: "确认当前 RFEM 模型状态", status: "in_progress" }],
    };
    streamMocks.stream.messages = [
      {
        id: "ai-mcp-waiting",
        type: "ai",
        content: "",
        tool_calls: [
          {
            id: "tool-call-mcp-start-rfem",
            name: "mcp__rfem__start_rfem",
            args: {},
          },
        ],
      },
    ] as never;

    render(<ChatLayout />);

    const runEvents = await screen.findByTestId("conversation-run-events");
    expect(within(runEvents).getByText("1 个工具")).toBeInTheDocument();
    expect(within(runEvents).queryByText("0 个工具")).not.toBeInTheDocument();
    expect(screen.getByLabelText("等待工具结果")).toBeInTheDocument();
    expect(screen.getByText("等待结果")).toBeInTheDocument();
  });

  it("parses OpenAI-style function arguments and marks ToolMessage errors", async () => {
    streamMocks.stream.messages = [
      {
        id: "ai-tool-call-arguments",
        type: "ai",
        content: "",
        additional_kwargs: {
          tool_calls: [
            {
              id: "tool-call-arguments-1",
              type: "function",
              function: {
                name: "web_search",
                arguments: '{"query":"LangChain tool calling UI"',
              },
            },
          ],
        },
      },
      {
        id: "tool-result-error-1",
        type: "tool",
        tool_call_id: "tool-call-arguments-1",
        content: "Tool error: search backend unavailable",
      },
    ] as never;

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).getByText("web_search")).toBeInTheDocument();
    expect(within(conversation).getByText(/LangChain tool calling UI/)).toBeInTheDocument();
    expect(within(conversation).getByText("参数不是有效 JSON，已按文本展示。")).toBeInTheDocument();
    expect(within(conversation).getByLabelText("工具执行失败")).toBeInTheDocument();
    expect(within(conversation).getByText(/search backend unavailable/)).toBeInTheDocument();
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
    expect(within(summary).getByText("RFEM 6 荷载组合")).toBeInTheDocument();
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
    expect(within(conversation).getAllByText("RFEM 不存在概念").length).toBeGreaterThan(0);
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
    expect(within(conversation).getAllByText("RFEM 6 荷载组合").length).toBeGreaterThan(0);
    expect(within(conversation).getByText("no_index")).toBeInTheDocument();
    expect(
      within(conversation).getByText("未找到可用的 Dlubal 知识索引，请先构建 Chroma 向量索引。"),
    ).toBeInTheDocument();
  });
});
