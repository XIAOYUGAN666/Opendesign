import type { SubagentDiscoverySnapshot } from "@langchain/react";
import { findKnowledgeSubagent } from "@/lib/agent-server/knowledge-subagent-discovery";

const snapshot = (
  id: string,
  namespace: readonly string[],
): SubagentDiscoverySnapshot => ({
  id,
  name: "knowledge-researcher",
  namespace,
  parentId: null,
  depth: 1,
  status: "running",
  taskInput: "合成桥梁资料",
  output: undefined,
  error: undefined,
  startedAt: new Date("2026-09-15T00:00:00Z"),
  completedAt: null,
});

describe("installed subagent discovery contract", () => {
  it("correlates a promoted execution namespace by snapshot id, not map key", () => {
    const discovered = new Map<string, SubagentDiscoverySnapshot>([
      ["tools:other-call", snapshot("other-call", ["tools:other-call"])],
      [
        "tools:task-call|child:execution-id",
        snapshot("task-call", ["tools:task-call", "child:execution-id"]),
      ],
    ]);

    expect(findKnowledgeSubagent(discovered, "task-call")?.namespace).toEqual([
      "tools:task-call",
      "child:execution-id",
    ]);
  });

  it("accepts a placeholder and fails closed on ambiguous matching ids", () => {
    const placeholder = snapshot("task-call", ["tools:task-call"]);
    expect(
      findKnowledgeSubagent(new Map([["pending", placeholder]]), "task-call"),
    ).toBe(placeholder);
    expect(
      findKnowledgeSubagent(
        new Map([
          ["placeholder", placeholder],
          [
            "execution",
            snapshot("task-call", ["tools:task-call", "child:run"]),
          ],
        ]),
        "task-call",
      ),
    ).toBeUndefined();
  });
});
