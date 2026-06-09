import { describe, expect, it } from "vitest";

import {
  parseMcpToolName,
  normalizeToolOutput,
  parseDlubalToolSummary,
  searchResults,
  withoutVerboseFields,
} from "../features/chat/lib/toolCalls";
import { buildToolCallGroups } from "../features/chat/lib/toolCallViews";

describe("chat tool call helpers", () => {
  it("normalizes tool output from ToolMessage content and JSON strings", () => {
    expect(normalizeToolOutput({ content: '{"answer":"done"}' })).toEqual({
      answer: "done",
    });
    expect(normalizeToolOutput('{"status":"ready"}')).toEqual({
      status: "ready",
    });
  });

  it("summarizes Dlubal tool calls with query, citations, and errors", () => {
    expect(
      parseDlubalToolSummary({
        callId: "call-1",
        name: "search_dlubal_knowledge",
        input: { query: "RFEM loads" },
        output: {
          status: "ready",
          hits: [
            { citation: "manual.pdf p.12", raw_content: "long body" },
            { title: "Fallback title" },
          ],
          error: null,
        },
        status: "finished",
      }),
    ).toEqual({
      status: "ready",
      query: "RFEM loads",
      citations: ["manual.pdf p.12", "Fallback title"],
      error: null,
    });
  });

  it("keeps search summaries concise and removes verbose raw fields", () => {
    expect(
      searchResults({
        results: [
          { title: "A", url: "https://example.com", content: "Summary", raw_content: "raw" },
        ],
      }),
    ).toEqual([{ title: "A", url: "https://example.com", content: "Summary" }]);
    expect(withoutVerboseFields({ nested: { raw_content: "hidden", title: "A" } })).toEqual({
      nested: { title: "A" },
    });
  });

  it("parses dynamic and control MCP tool names without binding to one server", () => {
    expect(parseMcpToolName("mcp__docs__search_docs")).toEqual({
      server: "docs",
      tool: "search_docs",
      isControl: false,
    });
    expect(parseMcpToolName("mcp__dlubal-rfem__get_object")).toEqual({
      server: "dlubal-rfem",
      tool: "get_object",
      isControl: false,
    });
    expect(parseMcpToolName("mcp_connect")).toEqual({
      server: "mcp",
      tool: "connect",
      isControl: true,
    });
    expect(parseMcpToolName("search_dlubal_knowledge")).toBeNull();
  });

  it("groups official stream tool calls by AI message and ignores duplicate message fallback", () => {
    const messages = [
      {
        id: "ai-with-tool",
        type: "ai",
        content: "",
        tool_calls: [{ id: "call-1", name: "web_search", args: { query: "南京天气" } }],
      },
      {
        id: "tool-result",
        type: "tool",
        tool_call_id: "call-1",
        content: '{"summary":"fallback result"}',
      },
    ] as never;
    const toolCalls = [
      {
        callId: "call-1",
        id: "call-1",
        name: "web_search",
        namespace: [],
        input: { query: "stream query" },
        args: { query: "stream query" },
        output: { summary: "official stream result" },
        status: "finished",
        error: undefined,
      },
    ] as never;

    const groups = buildToolCallGroups(messages, toolCalls);
    const grouped = groups.byMessageKey.get("ai-with-tool") ?? [];

    expect(grouped).toHaveLength(1);
    expect(grouped[0]).toMatchObject({ callId: "call-1", name: "web_search" });
    expect((grouped[0] as { source?: string }).source).toBeUndefined();
    expect(groups.unassigned).toEqual([]);
  });

  it("derives tool calls from AI function arguments and ToolMessage errors", () => {
    const messages = [
      {
        id: "ai-mcp-function-call",
        type: "ai",
        content: "",
        additional_kwargs: {
          tool_calls: [
            {
              id: "call-rfem-object-1",
              type: "function",
              function: {
                name: "mcp__dlubal-rfem__get_object",
                arguments: '{"no":1,"pathname":"members/member"}',
              },
            },
          ],
        },
      },
      {
        id: "rfem-tool-error",
        type: "tool",
        tool_call_id: "call-rfem-object-1",
        status: "error",
        content: "Tool error: RFEM API unavailable",
      },
    ] as never;

    const groups = buildToolCallGroups(messages, []);
    const grouped = groups.byMessageKey.get("ai-mcp-function-call") ?? [];

    expect(grouped).toHaveLength(1);
    expect(grouped[0]).toMatchObject({
      source: "message",
      callId: "call-rfem-object-1",
      name: "mcp__dlubal-rfem__get_object",
      input: { no: 1, pathname: "members/member" },
      status: "error",
      error: "RFEM API unavailable",
    });
  });

  it("keeps malformed function arguments as text for graceful UI fallback", () => {
    const messages = [
      {
        id: "ai-malformed-arguments",
        type: "ai",
        content: "",
        additional_kwargs: {
          tool_calls: [
            {
              id: "call-malformed-1",
              type: "function",
              function: {
                name: "web_search",
                arguments: '{"query":"LangChain UI"',
              },
            },
          ],
        },
      },
    ] as never;

    const groups = buildToolCallGroups(messages, []);
    const grouped = groups.byMessageKey.get("ai-malformed-arguments") ?? [];

    expect(grouped).toHaveLength(1);
    expect(grouped[0]).toMatchObject({
      source: "message",
      callId: "call-malformed-1",
      name: "web_search",
      input: '{"query":"LangChain UI"',
      status: "waiting",
    });
  });

  it("marks message-only tool calls without ToolMessage results as waiting snapshots", () => {
    const messages = [
      {
        id: "ai-mcp-waiting",
        type: "ai",
        content: "",
        tool_calls: [
          {
            id: "call-mcp-start-1",
            name: "mcp__rfem__start_rfem",
            args: {},
          },
        ],
      },
    ] as never;

    const groups = buildToolCallGroups(messages, []);
    const grouped = groups.byMessageKey.get("ai-mcp-waiting") ?? [];

    expect(grouped).toHaveLength(1);
    expect(grouped[0]).toMatchObject({
      source: "message",
      callId: "call-mcp-start-1",
      name: "mcp__rfem__start_rfem",
      status: "waiting",
    });
  });
});
