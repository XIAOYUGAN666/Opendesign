import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  McpServerManagerProvider,
  useMcpServerManager,
} from "@/mcp/McpServerManagerProvider";

const SERVER_ID = "server-a";

const mocks = vi.hoisted(() => ({
  clearMcpServerLogs: vi.fn(),
  getMcpServerLogs: vi.fn(),
  installMcpServer: vi.fn(),
  listMcpTools: vi.fn(),
  listPlugins: vi.fn(),
  refreshMcpHealth: vi.fn(),
  setMcpToolVisibility: vi.fn(),
  startMcpServer: vi.fn(),
  stopMcpServer: vi.fn(),
}));

vi.mock("@/lib/commands", () => ({
  clearMcpServerLogs: mocks.clearMcpServerLogs,
  getMcpServerLogs: mocks.getMcpServerLogs,
  installMcpServer: mocks.installMcpServer,
  listMcpTools: mocks.listMcpTools,
  listPlugins: mocks.listPlugins,
  refreshMcpHealth: mocks.refreshMcpHealth,
  setMcpToolVisibility: mocks.setMcpToolVisibility,
  startMcpServer: mocks.startMcpServer,
  stopMcpServer: mocks.stopMcpServer,
}));

vi.mock("@tauri-apps/api/event", () => ({
  listen: vi.fn(() => Promise.resolve(vi.fn())),
}));

function Harness() {
  const manager = useMcpServerManager();
  const plugin = manager.catalog[0];
  const server = plugin ? manager.serverById(plugin.id) : null;
  const status = plugin ? manager.statusForPlugin(plugin) : "missing";

  return (
    <div>
      <output aria-label="status">{status}</output>
      <output aria-label="url">{server?.url ?? ""}</output>
      <output aria-label="error">{manager.error ?? server?.error ?? ""}</output>
      <button type="button" onClick={() => void manager.startServer(SERVER_ID)}>
        start
      </button>
    </div>
  );
}

describe("McpServerManagerProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.listPlugins.mockResolvedValue([
      {
        id: SERVER_ID,
        name: "Server A",
        version: "0.1.0",
        description: "Test MCP server",
        kind: "mcp",
        installState: "installed",
      },
    ]);
    mocks.listMcpTools.mockResolvedValue({ serverId: SERVER_ID, tools: [] });
    mocks.getMcpServerLogs.mockResolvedValue([]);
  });

  it("uses the Tauri lifecycle snapshot instead of inferring the next status", async () => {
    const user = userEvent.setup();
    mocks.startMcpServer.mockResolvedValueOnce({
      serverId: SERVER_ID,
      status: "error",
      url: null,
      error: "MCP server did not become ready",
    });

    render(
      <McpServerManagerProvider>
        <Harness />
      </McpServerManagerProvider>,
    );

    await waitFor(() => {
      expect(screen.getByLabelText("status").textContent).toBe("stopped");
    });

    await user.click(screen.getByRole("button", { name: "start" }));

    await waitFor(() => {
      expect(screen.getByLabelText("status").textContent).toBe("error");
    });
    expect(screen.getByLabelText("url").textContent).toBe("");
    expect(screen.getByLabelText("error").textContent).toBe(
      "MCP server did not become ready",
    );
  });
});
