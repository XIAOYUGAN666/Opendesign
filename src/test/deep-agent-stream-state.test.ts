import { describe, expect, it } from "vitest";

import {
  normalizeDeepAgentTodos,
  normalizeMcpRunSnapshot,
  subagentListFromStream,
} from "../features/chat/lib/deepAgentStream";

describe("deep agent stream selectors", () => {
  it("normalizes Deep Agents todos from stream.values.todos", () => {
    expect(
      normalizeDeepAgentTodos([
        { content: "检索 RFEM 文档", status: "completed" },
        { content: "检查模型", status: "in_progress" },
        { content: "", status: "pending" },
        { content: "bad", status: "unknown" },
      ]),
    ).toEqual([
      { content: "检索 RFEM 文档", status: "completed" },
      { content: "检查模型", status: "in_progress" },
    ]);
  });

  it("normalizes MCP run snapshot", () => {
    expect(
      normalizeMcpRunSnapshot({
        enabled_mcp_servers: ["rfem"],
        enabled_tool_groups: ["rfem.read"],
      }),
    ).toEqual({
      enabledMcpServers: ["rfem"],
      enabledToolGroups: ["rfem.read"],
    });
  });

  it("turns stream.subagents map into stable cards", () => {
    const stream = {
      subagents: new Map([
        ["call-2", { id: "call-2", name: "rfem-engineer", status: "completed" }],
        ["call-1", { id: "call-1", name: "knowledge-researcher", status: "started" }],
      ]),
    };

    expect(subagentListFromStream(stream).map((item) => item.id)).toEqual([
      "call-1",
      "call-2",
    ]);
  });
});
