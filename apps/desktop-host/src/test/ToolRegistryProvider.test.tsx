import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import {
  RFEM_PROVIDER_ID,
  ToolRegistryProvider,
  useToolRegistry,
} from "../mcp/ToolRegistryProvider";
import type {
  ToolCallHistoryRecord,
  ToolRegistrySnapshot,
} from "../lib/toolRegistry";
import type { PluginCatalogEntry } from "../lib/pluginCatalog";
import * as commands from "../lib/commands";

vi.mock("../lib/commands", () => ({
  startAgentServer: vi.fn(),
  getToolRegistry: vi.fn(),
  startMcpServer: vi.fn(),
  stopMcpServer: vi.fn(),
  refreshMcpHealth: vi.fn(),
  setMcpToolEnabled: vi.fn(),
  listRecentToolCalls: vi.fn(),
  listPlugins: vi.fn(),
  installPlugin: vi.fn(),
}));

const baseSnapshot = (overrides: Partial<ToolRegistrySnapshot> = {}) => ({
  revision: 1,
  updatedAt: "2026-06-21T00:00:00Z",
  providers: [
    {
      id: RFEM_PROVIDER_ID,
      name: "Dlubal RFEM",
      kind: "mcp",
      status: "stopped",
      version: "0.2.0",
    },
  ],
  tools: [
    {
      name: "dlubal_rfem_get_active_model_info",
      displayName: "读取当前模型",
      provider: RFEM_PROVIDER_ID,
      kind: "mcp",
      category: "read",
      risk: "read",
      enabled: true,
      description: "Read active RFEM model metadata.",
      source: "manifest",
      interrupt: { required: false, allowedDecisions: [], description: "" },
    },
    {
      name: "dlubal_rfem_run_rfem_script",
      displayName: "执行 RFEM 脚本",
      provider: RFEM_PROVIDER_ID,
      kind: "mcp",
      category: "execute",
      risk: "execute",
      enabled: true,
      description: "Execute RFEM script.",
      source: "manifest",
      interrupt: {
        required: true,
        allowedDecisions: ["approve", "reject"],
        description: "确认执行 RFEM 脚本",
      },
    },
  ],
  ...overrides,
}) satisfies ToolRegistrySnapshot;

const history = [
  {
    id: "call-1",
    providerId: RFEM_PROVIDER_ID,
    toolName: "dlubal_rfem_get_active_model_info",
    status: "complete",
    startedAt: "2026-06-21T00:00:00Z",
    durationMs: 14,
    risk: "read",
  },
] satisfies ToolCallHistoryRecord[];

const catalog = [
  {
    id: RFEM_PROVIDER_ID,
    name: "Dlubal RFEM",
    version: "0.2.0",
    description: "First-party MCP server for controlling RFEM.",
    kind: "mcp",
    installState: "installed",
  },
] satisfies PluginCatalogEntry[];

function Harness() {
  const registry = useToolRegistry();
  return (
    <div>
      <div>revision:{registry.registry?.revision ?? "-"}</div>
      <div>provider:{registry.provider?.status ?? "-"}</div>
      <div>tools:{registry.enabledToolsCount}/{registry.tools.length}</div>
      <div>history:{registry.history.length}</div>
      <div>
        catalog:
        {registry.catalog
          .map((plugin) => `${plugin.id}:${plugin.installState}`)
          .join(",")}
      </div>
      <div>installing:{registry.installingProviderId ?? "-"}</div>
      <div>error:{registry.error ?? "-"}</div>
      <button type="button" onClick={() => registry.reload()}>
        reload
      </button>
      <button type="button" onClick={() => registry.startProvider()}>
        start
      </button>
      <button type="button" onClick={() => registry.stopProvider()}>
        stop
      </button>
      <button type="button" onClick={() => registry.refreshHealth()}>
        refresh
      </button>
      <button
        type="button"
        onClick={() => registry.setToolEnabled("dlubal_rfem_run_rfem_script", false)}
      >
        disable script
      </button>
      <button type="button" onClick={() => registry.refreshHistory()}>
        history
      </button>
      <button type="button" onClick={() => registry.installProvider(RFEM_PROVIDER_ID)}>
        install
      </button>
    </div>
  );
}

describe("ToolRegistryProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getToolRegistry).mockResolvedValue(baseSnapshot());
    vi.mocked(commands.startMcpServer).mockResolvedValue(
      baseSnapshot({
        revision: 2,
        providers: [
          {
            id: RFEM_PROVIDER_ID,
            name: "Dlubal RFEM",
            kind: "mcp",
            status: "running",
            endpoint: "http://127.0.0.1:8765/mcp",
          },
        ],
      }),
    );
    vi.mocked(commands.stopMcpServer).mockResolvedValue(
      baseSnapshot({ revision: 3 }),
    );
    vi.mocked(commands.refreshMcpHealth).mockResolvedValue(
      baseSnapshot({ revision: 4 }),
    );
    vi.mocked(commands.setMcpToolEnabled).mockResolvedValue(
      baseSnapshot({
        revision: 5,
        tools: baseSnapshot().tools.map((tool) =>
          tool.name === "dlubal_rfem_run_rfem_script"
            ? { ...tool, enabled: false }
            : tool,
        ),
      }),
    );
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue(history);
    vi.mocked(commands.listPlugins).mockResolvedValue(catalog);
    vi.mocked(commands.installPlugin).mockResolvedValue(
      baseSnapshot({ revision: 6 }),
    );
  });

  it("loads the fixed RFEM provider, plugin catalog, tools, and recent history on mount", async () => {
    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );

    expect(await screen.findByText("revision:1")).toBeInTheDocument();
    expect(screen.getByText("provider:stopped")).toBeInTheDocument();
    expect(screen.getByText("tools:2/2")).toBeInTheDocument();
    expect(screen.getByText("history:1")).toBeInTheDocument();
    expect(
      screen.getByText(`catalog:${RFEM_PROVIDER_ID}:installed`),
    ).toBeInTheDocument();
    expect(commands.startAgentServer).toHaveBeenCalledOnce();
    expect(commands.getToolRegistry).toHaveBeenCalledOnce();
    expect(commands.listPlugins).toHaveBeenCalledOnce();
    expect(commands.listRecentToolCalls).toHaveBeenCalledWith(100);
  });

  it("installs a catalog plugin and reloads catalog state", async () => {
    const user = userEvent.setup();
    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );
    await screen.findByText("revision:1");

    await user.click(screen.getByRole("button", { name: "install" }));

    expect(commands.installPlugin).toHaveBeenCalledWith(RFEM_PROVIDER_ID);
    expect(await screen.findByText("revision:6")).toBeInTheDocument();
    expect(screen.getByText("installing:-")).toBeInTheDocument();
    expect(commands.listPlugins).toHaveBeenCalledTimes(2);
  });

  it("starts, stops, refreshes health, and refreshes history through Tauri commands", async () => {
    const user = userEvent.setup();
    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );
    await screen.findByText("revision:1");

    await user.click(screen.getByRole("button", { name: "start" }));
    expect(await screen.findByText("provider:running")).toBeInTheDocument();
    expect(commands.startMcpServer).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    await user.click(screen.getByRole("button", { name: "stop" }));
    expect(await screen.findByText("revision:3")).toBeInTheDocument();
    expect(commands.stopMcpServer).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    await user.click(screen.getByRole("button", { name: "refresh" }));
    expect(await screen.findByText("revision:4")).toBeInTheDocument();
    expect(commands.refreshMcpHealth).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    await user.click(screen.getByRole("button", { name: "history" }));
    expect(commands.listRecentToolCalls).toHaveBeenLastCalledWith(100);
  });

  it("optimistically toggles a tool and rolls back on command failure", async () => {
    const user = userEvent.setup();
    vi.mocked(commands.setMcpToolEnabled).mockRejectedValueOnce(
      new Error("toggle failed"),
    );
    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );
    await screen.findByText("tools:2/2");

    await user.click(screen.getByRole("button", { name: "disable script" }));

    expect(await screen.findByText("tools:2/2")).toBeInTheDocument();
    expect(screen.getByText("error:toggle failed")).toBeInTheDocument();
    expect(commands.setMcpToolEnabled).toHaveBeenCalledWith(
      RFEM_PROVIDER_ID,
      "dlubal_rfem_run_rfem_script",
      false,
    );
  });

  it("keeps the newest registry response when reload requests race", async () => {
    const user = userEvent.setup();
    let resolveFirst!: (snapshot: ToolRegistrySnapshot) => void;
    let resolveSecond!: (snapshot: ToolRegistrySnapshot) => void;
    vi.mocked(commands.getToolRegistry)
      .mockReturnValueOnce(
        new Promise((resolve) => {
          resolveFirst = resolve;
        }),
      )
      .mockReturnValueOnce(
        new Promise((resolve) => {
          resolveSecond = resolve;
        }),
      );

    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );
    await user.click(screen.getByRole("button", { name: "reload" }));

    resolveSecond(baseSnapshot({ revision: 20 }));
    expect(await screen.findByText("revision:20")).toBeInTheDocument();

    resolveFirst(baseSnapshot({ revision: 10 }));
    await waitFor(() => {
      expect(screen.getByText("revision:20")).toBeInTheDocument();
    });
  });
});
