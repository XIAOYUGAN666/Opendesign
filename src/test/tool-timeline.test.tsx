import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { assembledToolCall, deferred, mockAdminFetch, streamMocks } from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Tool timeline", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  function openToolCard(card: HTMLElement): HTMLElement {
    const trigger = within(card).getByRole("button", { name: /工具详情/ });
    if (trigger.getAttribute("aria-expanded") === "false") {
      fireEvent.click(trigger);
    }
    return card;
  }

  async function renderedToolCards(): Promise<HTMLElement[]> {
    const conversation = await screen.findByTestId("conversation-message-list");
    return within(conversation).findAllByTestId("tool-call-card");
  }

  it("renders tool calls as independent AI Elements style cards without an outer group", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "mcp__rfem__create_model",
        callId: "tool-call-ai-elements-complete",
        input: { model_name: "工字钢梁_1m" },
        output: { model_name: "工字钢梁_1m", status: "created" },
        status: "finished",
      }),
      assembledToolCall({
        name: "database_query",
        callId: "tool-call-ai-elements-running",
        input: { database: "analytics" },
        output: undefined,
        status: "running",
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    expect(within(conversation).queryByTestId("local-tool-group")).not.toBeInTheDocument();
    const cards = await renderedToolCards();
    expect(cards).toHaveLength(2);
    expect(within(cards[0]).getByText("mcp__rfem__create_model")).toBeInTheDocument();
    expect(within(cards[0]).getByText("完成")).toBeInTheDocument();
    expect(within(cards[1]).getByText("database_query")).toBeInTheDocument();
    expect(within(cards[1]).getByText("运行中")).toBeInTheDocument();

    const completedTrigger = within(cards[0]).getByRole("button", { name: /工具详情/ });
    const runningTrigger = within(cards[1]).getByRole("button", { name: /工具详情/ });
    await waitFor(() => {
      expect(completedTrigger).toHaveAttribute("aria-expanded", "false");
    });
    expect(runningTrigger).toHaveAttribute("aria-expanded", "true");

    openToolCard(cards[0]);
    expect(within(cards[0]).getByText("参数")).toBeInTheDocument();
    expect(within(cards[0]).getAllByText(/"model_name": "工字钢梁_1m"/).length).toBeGreaterThan(0);
    await waitFor(() => {
      expect(within(cards[0]).getByText("结果")).toBeInTheDocument();
      expect(within(cards[0]).getByText(/"status": "created"/)).toBeInTheDocument();
    });
  });

  it("auto-collapses a running tool card when it completes", async () => {
    const status = deferred<"finished">();
    streamMocks.stream.toolCalls = [
      {
        name: "tavily_search",
        callId: "tool-call-collapse-1",
        namespace: [],
        input: { query: "南京 当前资讯" },
        output: Promise.resolve({
          query: "南京 当前资讯",
          results: [
            {
              title: "南京天气",
              url: "https://example.com/nanjing-weather",
              content: "南京约 28°C。",
            },
          ],
        }),
        status: status.promise,
        error: Promise.resolve(undefined),
      },
    ];

    render(<ChatLayout />);

    const [card] = await renderedToolCards();
    const trigger = within(card).getByRole("button", { name: /工具详情/ });
    expect(trigger).toHaveAttribute("aria-expanded", "true");

    await act(async () => {
      status.resolve("finished");
      await status.promise;
    });

    await waitFor(() => {
      expect(trigger).toHaveAttribute("aria-expanded", "false");
    });
    expect(within(card).queryByText(/28°C/)).not.toBeInTheDocument();

    openToolCard(card);
    await waitFor(() => {
      expect(within(card).getByText(/28°C/)).toBeInTheDocument();
      expect(within(card).getByText("完成")).toBeInTheDocument();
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
      const running = within(conversation).getByLabelText("工具运行中");
      expect(running).toBeInTheDocument();
      expect(running).toHaveAttribute("aria-live", "polite");
      expect(within(conversation).getByLabelText("工具错误")).toBeInTheDocument();
      expect(
        within(conversation).getByText("Error when trying to get object: RFEM API unavailable"),
      ).toBeInTheDocument();
    });
  });

  it("uses one unified JSON view for web, MCP, Dlubal, and unknown tools", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "search_dlubal_knowledge",
        callId: "tool-call-dlubal-unified",
        input: { query: "RFEM 6 荷载组合", k: 5 },
        output: {
          status: "ready",
          query: "RFEM 6 荷载组合",
          hits: [{ citation: "RFEM6用户手册.pdf p.12", title: "RFEM6用户手册" }],
          error: null,
        },
      }),
      assembledToolCall({
        name: "mcp__docs__read_doc",
        callId: "tool-call-mcp-unified",
        input: { id: "doc-1" },
        output: {
          content: [{ type: "text", text: "Found beam design notes" }],
        },
      }),
      assembledToolCall({
        name: "custom_business_tool",
        callId: "tool-call-custom-unified",
        input: { account_id: "acct-1" },
        output: { status: "ok", value: 42 },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    const cards = await renderedToolCards();
    expect(cards).toHaveLength(3);
    expect(within(conversation).queryByTestId("dlubal-tool-summary")).not.toBeInTheDocument();
    expect(within(conversation).queryByTestId("generic-mcp-tool-card")).not.toBeInTheDocument();
    expect(within(conversation).queryByText("参数摘要")).not.toBeInTheDocument();
    expect(within(conversation).queryByText("原始数据")).not.toBeInTheDocument();

    cards.forEach(openToolCard);
    await waitFor(() => {
      expect(within(cards[0]).getAllByText(/"query": "RFEM 6 荷载组合"/).length).toBeGreaterThan(0);
      expect(within(cards[0]).getByText(/"citation": "RFEM6用户手册.pdf p.12"/)).toBeInTheDocument();
      expect(within(cards[1]).getByText(/"text": "Found beam design notes"/)).toBeInTheDocument();
      expect(within(cards[2]).getByText(/"value": 42/)).toBeInTheDocument();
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
    const [card] = await renderedToolCards();
    expect(within(card).getByText("web_search")).toBeInTheDocument();
    expect(within(card).getByText("完成")).toBeInTheDocument();
    openToolCard(card);
    expect(within(card).getAllByText(/南京天气/).length).toBeGreaterThan(0);
    expect(within(card).getByText(/南京晴到多云/)).toBeInTheDocument();
    expect(within(conversation).queryByTestId("empty-assistant-message")).not.toBeInTheDocument();
  });

  it("counts pending message tool calls in the run status header", async () => {
    streamMocks.stream.values = {
      messages: [],
      todos: [{ content: "确认当前 RFEM 模型状态", status: "in_progress" }],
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
    expect(within(runEvents).getByText("当前计划")).toBeInTheDocument();
    expect(screen.getByLabelText("工具待处理")).toBeInTheDocument();
    expect(screen.getAllByText("待处理").length).toBeGreaterThan(0);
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

    const [card] = await renderedToolCards();
    expect(within(card).getByText("web_search")).toBeInTheDocument();
    expect(within(card).getByLabelText("工具错误")).toBeInTheDocument();
    expect(within(card).getByText(/LangChain tool calling UI/)).toBeInTheDocument();
    expect(within(card).getByText(/search backend unavailable/)).toBeInTheDocument();
  });

  it("shows denied tool calls as expanded denied cards", async () => {
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "mcp__rfem__create_model",
        callId: "tool-call-denied",
        input: { model_name: "工字钢梁_1m" },
        output: "用户已拒绝执行工具调用。",
        status: "finished",
      }),
    ];

    render(<ChatLayout />);

    const [card] = await renderedToolCards();
    const trigger = within(card).getByRole("button", { name: /工具详情/ });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(within(card).getByLabelText("工具已拒绝")).toBeInTheDocument();
    expect(within(card).getByText("已拒绝")).toBeInTheDocument();
    expect(within(card).getByText(/用户已拒绝执行工具调用/)).toBeInTheDocument();
  });
});
