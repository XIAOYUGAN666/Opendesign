import { describe, expect, it } from "vitest";
import { summarizeToolRegistry } from "../lib/toolRegistry";

describe("summarizeToolRegistry", () => {
  it("counts running providers and enabled tools", () => {
    const summary = summarizeToolRegistry({
      revision: 2,
      updatedAt: "2026-06-17T00:00:00Z",
      providers: [
        { id: "dlubal-rfem-mcp_server", kind: "mcp", status: "running", endpoint: "http://127.0.0.1:8765/mcp" },
        { id: "office", kind: "mcp", status: "stopped" },
      ],
      tools: [
        {
          name: "dlubal_rfem.get_active_model_info",
          provider: "dlubal-rfem-mcp_server",
          kind: "mcp",
          risk: "read",
          enabled: true,
          interrupt: { required: false, allowedDecisions: [], description: "Read-only" },
        },
      ],
    });

    expect(summary).toEqual({
      revision: 2,
      runningProviders: 1,
      enabledTools: 1,
    });
  });
});
