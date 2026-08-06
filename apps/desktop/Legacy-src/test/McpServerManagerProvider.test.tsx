import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  McpServerManagerProvider,
  useMcpServerManager,
} from "@/mcp/McpServerManagerProvider";

const SERVER_ID = "server-a";
const CONNECTOR_ID = "connector-a";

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
  uninstallMcpServer: vi.fn(),
  stream: undefined as { client: unknown } | undefined,
  store: new Map<string, Record<string, unknown>>(),
  getItem: vi.fn(),
  putItem: vi.fn(),
  searchItems: vi.fn(),
  deleteItem: vi.fn(),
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
  uninstallMcpServer: mocks.uninstallMcpServer,
}));

vi.mock("@tauri-apps/api/event", () => ({
  listen: vi.fn(() => Promise.resolve(vi.fn())),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainStream: () => mocks.stream,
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
      <button type="button" onClick={() => void manager.refreshTools(SERVER_ID)}>
        refresh tools
      </button>
      <button
        type="button"
        onClick={() => void manager.setToolPolicy(SERVER_ID, "health_check", "block")}
      >
        block tool
      </button>
      <button
        type="button"
        onClick={() => void manager.setToolPolicy(SERVER_ID, "health_check", "ask")}
      >
        ask tool
      </button>
      <button type="button" onClick={() => void manager.uninstallServer(SERVER_ID)}>
        uninstall
      </button>
      <output aria-label="tool policy">
        {manager.toolPolicyForServer(SERVER_ID, "health_check") ?? ""}
      </output>
      <output aria-label="tool policy disabled">
        {String(manager.isToolPolicyChangeDisabled(SERVER_ID, "health_check"))}
      </output>
    </div>
  );
}

describe("McpServerManagerProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.stream = undefined;
    mocks.store.clear();
    mocks.getItem.mockImplementation(async (namespace: readonly string[], key: string) => {
      const value = mocks.store.get(`${namespace.join("/")}:${key}`);
      return value ? { namespace, key, value } : null;
    });
    mocks.putItem.mockImplementation(
      async (namespace: readonly string[], key: string, value: Record<string, unknown>) => {
        mocks.store.set(`${namespace.join("/")}:${key}`, value);
      },
    );
    mocks.searchItems.mockResolvedValue({ items: [] });
    mocks.deleteItem.mockResolvedValue(undefined);
    mocks.listPlugins.mockResolvedValue([
      {
        id: SERVER_ID,
        connectorInstanceId: CONNECTOR_ID,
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

  it("migrates a missing Store policy once, then keeps Store policy and visibility aligned", async () => {
    const user = userEvent.setup();
    mocks.stream = {
      client: {
        store: {
          getItem: mocks.getItem,
          putItem: mocks.putItem,
          searchItems: mocks.searchItems,
          deleteItem: mocks.deleteItem,
        },
        threads: {},
      },
    };
    mocks.listMcpTools.mockResolvedValue({
      serverId: SERVER_ID,
      tools: [
        {
          key: "tool:health_check",
          name: "health_check",
          title: "Health check",
          description: "Read status",
          tags: ["read"],
          enabled: true,
          annotations: { readOnlyHint: true },
        },
      ],
    });

    render(
      <McpServerManagerProvider>
        <Harness />
      </McpServerManagerProvider>,
    );

    await user.click(screen.getByRole("button", { name: "refresh tools" }));

    await waitFor(() => {
      expect(screen.getByLabelText("tool policy").textContent).toBe("always_allow");
    });
    expect(mocks.putItem).toHaveBeenCalledTimes(1);
    expect(mocks.putItem).toHaveBeenCalledWith(
      ["opendesign", "approval", "tools", CONNECTOR_ID],
      "health_check",
      { schema_version: 1, policy: "always_allow" },
      { index: false },
    );

    await user.click(screen.getByRole("button", { name: "refresh tools" }));

    await waitFor(() => {
      expect(mocks.putItem).toHaveBeenCalledTimes(1);
    });

    mocks.setMcpToolVisibility.mockResolvedValue({
      serverId: SERVER_ID,
      tools: [
        {
          key: "tool:health_check",
          name: "health_check",
          tags: ["read"],
          enabled: false,
          annotations: { readOnlyHint: true },
        },
      ],
    });
    await user.click(screen.getByRole("button", { name: "block tool" }));

    await waitFor(() => {
      expect(mocks.setMcpToolVisibility).toHaveBeenCalledWith(
        SERVER_ID,
        "health_check",
        false,
      );
    });
    expect(mocks.store.get("opendesign/approval/tools/connector-a:health_check")).toEqual({
      schema_version: 1,
      policy: "block",
    });
  });

  it("restores the Store policy when blocking visibility fails", async () => {
    const user = userEvent.setup();
    mocks.stream = {
      client: {
        store: {
          getItem: mocks.getItem,
          putItem: mocks.putItem,
          searchItems: mocks.searchItems,
          deleteItem: mocks.deleteItem,
        },
        threads: {},
      },
    };
    mocks.store.set("opendesign/approval/tools/connector-a:health_check", {
      schema_version: 1,
      policy: "ask",
    });
    mocks.listMcpTools.mockResolvedValue({
      serverId: SERVER_ID,
      tools: [
        {
          key: "tool:health_check",
          name: "health_check",
          tags: ["read"],
          enabled: true,
          annotations: { readOnlyHint: true },
        },
      ],
    });
    mocks.setMcpToolVisibility.mockRejectedValueOnce(new Error("visibility unavailable"));

    render(
      <McpServerManagerProvider>
        <Harness />
      </McpServerManagerProvider>,
    );
    await user.click(screen.getByRole("button", { name: "refresh tools" }));
    await waitFor(() => {
      expect(screen.getByLabelText("tool policy").textContent).toBe("ask");
    });

    await user.click(screen.getByRole("button", { name: "block tool" }));

    await waitFor(() => {
      expect(screen.getByLabelText("error").textContent).toContain("无法阻止 health_check");
    });
    expect(mocks.store.get("opendesign/approval/tools/connector-a:health_check")).toEqual({
      schema_version: 1,
      policy: "ask",
    });
    expect(screen.getByLabelText("tool policy disabled").textContent).toBe("true");
  });

  it("rehides a blocked tool when enabling succeeds but Store save fails", async () => {
    const user = userEvent.setup();
    mocks.stream = {
      client: {
        store: {
          getItem: mocks.getItem,
          putItem: mocks.putItem,
          searchItems: mocks.searchItems,
          deleteItem: mocks.deleteItem,
        },
        threads: {},
      },
    };
    mocks.store.set("opendesign/approval/tools/connector-a:health_check", {
      schema_version: 1,
      policy: "block",
    });
    mocks.listMcpTools.mockResolvedValue({
      serverId: SERVER_ID,
      tools: [
        {
          key: "tool:health_check",
          name: "health_check",
          tags: ["read"],
          enabled: false,
          annotations: { readOnlyHint: true },
        },
      ],
    });
    mocks.setMcpToolVisibility
      .mockResolvedValueOnce({
        serverId: SERVER_ID,
        tools: [
          {
            key: "tool:health_check",
            name: "health_check",
            tags: ["read"],
            enabled: true,
            annotations: { readOnlyHint: true },
          },
        ],
      })
      .mockResolvedValueOnce({
        serverId: SERVER_ID,
        tools: [
          {
            key: "tool:health_check",
            name: "health_check",
            tags: ["read"],
            enabled: false,
            annotations: { readOnlyHint: true },
          },
        ],
      });
    mocks.putItem.mockRejectedValueOnce(new Error("Store write failed"));

    render(
      <McpServerManagerProvider>
        <Harness />
      </McpServerManagerProvider>,
    );
    await user.click(screen.getByRole("button", { name: "refresh tools" }));
    await waitFor(() => {
      expect(screen.getByLabelText("tool policy").textContent).toBe("block");
    });

    await user.click(screen.getByRole("button", { name: "ask tool" }));

    await waitFor(() => {
      expect(screen.getByLabelText("error").textContent).toContain("已重新隐藏");
    });
    expect(mocks.setMcpToolVisibility.mock.calls.slice(-2)).toEqual([
      [SERVER_ID, "health_check", true],
      [SERVER_ID, "health_check", false],
    ]);
  });

  it("uninstalls through Tauri before deleting the returned connector policies", async () => {
    const user = userEvent.setup();
    mocks.stream = {
      client: {
        store: {
          getItem: mocks.getItem,
          putItem: mocks.putItem,
          searchItems: mocks.searchItems,
          deleteItem: mocks.deleteItem,
        },
        threads: {},
      },
    };
    mocks.uninstallMcpServer.mockResolvedValue({
      serverId: SERVER_ID,
      connectorInstanceId: "removed-connector",
    });
    mocks.searchItems.mockResolvedValue({
      items: [
        {
          namespace: ["opendesign", "approval", "tools", "removed-connector"],
          key: "health_check",
          value: { policy: "ask" },
        },
      ],
    });

    render(
      <McpServerManagerProvider>
        <Harness />
      </McpServerManagerProvider>,
    );
    await waitFor(() => {
      expect(screen.getByLabelText("status").textContent).toBe("stopped");
    });

    await user.click(screen.getByRole("button", { name: "uninstall" }));

    await waitFor(() => {
      expect(mocks.deleteItem).toHaveBeenCalledWith(
        ["opendesign", "approval", "tools", "removed-connector"],
        "health_check",
      );
    });
    expect(mocks.uninstallMcpServer.mock.invocationCallOrder[0]).toBeLessThan(
      mocks.deleteItem.mock.invocationCallOrder[0],
    );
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
