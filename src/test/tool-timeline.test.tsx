import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  assembledToolCall,
  mockAdminFetch,
  streamMocks,
} from "./chat-harness";

import { ChatLayout } from "../components/ChatLayout";

describe("Tool timeline", () => {
  beforeEach(() => {
    mockAdminFetch();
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

  it("copies raw tool input and output from the expanded raw data panel", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamMocks.stream.toolCalls = [
      assembledToolCall({
        name: "get_weather",
        callId: "tool-call-copy-1",
        input: { city: "南京" },
        output: { temperature: "28°C" },
      }),
    ];

    render(<ChatLayout />);

    const conversation = await screen.findByTestId("conversation-message-list");
    await waitFor(() => {
      expect(within(conversation).getByText(/28°C/)).toBeInTheDocument();
    });
    fireEvent.click(within(conversation).getByText("原始数据"));
    fireEvent.click(within(conversation).getByRole("button", { name: "复制输入" }));
    fireEvent.click(within(conversation).getByRole("button", { name: "复制输出" }));

    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("南京"));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("28°C"));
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
});



