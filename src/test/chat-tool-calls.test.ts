import { describe, expect, it } from "vitest";

import {
  normalizeToolOutput,
  parseDlubalToolSummary,
  searchResults,
  withoutVerboseFields,
} from "../features/chat/lib/toolCalls";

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
});
