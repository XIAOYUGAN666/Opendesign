import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { McpConfig } from "../features/chat/assistant-ui/McpConfig";
import { buildOpenDesignMcpConnectors, toAssistantUiMcpConnector } from "../features/chat/features/mcp/mcp-connectors";

describe("assistant-ui MCP composer entry", () => {
  it("uses the assistant-ui MCP entry instead of the legacy thread dialog", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ servers: [] })));
    vi.stubGlobal("fetch", fetchMock);

    render(<McpConfig threadId="thread-a" />);

    const trigger = screen.getByRole("button", { name: "配置 MCP" });
    expect(trigger).toHaveAttribute("data-mcp-storage-thread", "thread-a");
    expect(screen.queryByRole("dialog", { name: "MCP 线程设置" })).not.toBeInTheDocument();

    fireEvent.click(trigger);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/threads/thread-a/mcp/storage");
    });
  });

  it("does not expose backend token references to browser connector presets", () => {
    const [preset] = buildOpenDesignMcpConnectors();
    const browserConnector = toAssistantUiMcpConnector(preset);

    expect(preset.auth).toEqual({ type: "bearer", token_ref: "rfem.internal_token" });
    expect(JSON.stringify(browserConnector)).not.toContain("token_ref");
  });
});
