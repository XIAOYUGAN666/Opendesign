import { describe, expect, it, vi } from "vitest";

import { createOpenDesignMcpStorage } from "../features/chat/features/mcp/mcp-storage";
import { buildOpenDesignMcpConnectors } from "../features/chat/features/mcp/mcp-connectors";

describe("assistant-ui MCP bridge", () => {
  it("loads and saves thread scoped MCP servers through backend storage", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith("/api/threads/thread-a/mcp/storage") && !init) {
        return new Response(JSON.stringify({ servers: [{ id: "rfem", connected: true }] }));
      }
      if (String(input).endsWith("/api/threads/thread-a/mcp/storage") && init?.method === "PUT") {
        return new Response(JSON.stringify({ servers: [{ id: "rfem", connected: false }] }));
      }
      throw new Error(`Unexpected request: ${String(input)}`);
    });
    const storage = createOpenDesignMcpStorage({
      threadId: "thread-a",
      fetchImpl: fetchMock as typeof fetch,
    });

    await expect(storage.load()).resolves.toEqual({ servers: [{ id: "rfem", connected: true }] });
    await expect(storage.save({ servers: [{ id: "rfem", connected: false }] })).resolves.toEqual({
      servers: [{ id: "rfem", connected: false }],
    });
  });

  it("exposes RFEM as an assistant-ui MCP connector preset", () => {
    const connectors = buildOpenDesignMcpConnectors();

    expect(connectors.some((connector) => connector.id === "rfem")).toBe(true);
  });
});
