import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  CapabilityManagerProvider,
  useCapabilityManager,
} from "../capabilities/CapabilityManagerProvider";
import type { PluginCatalogEntry } from "../lib/pluginCatalog";
import type {
  ToolCallHistoryRecord,
  ToolRegistrySnapshot,
} from "../lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";
import * as commands from "../lib/commands";

vi.mock("../lib/commands", () => ({
  startAgentServer: vi.fn(),
  getToolRegistry: vi.fn(),
  getToolRuntimeState: vi.fn(),
  setRuntimeToolEnabled: vi.fn(),
  startMcpServer: vi.fn(),
  stopMcpServer: vi.fn(),
  refreshMcpHealth: vi.fn(),
  listRecentToolCalls: vi.fn(),
  listPlugins: vi.fn(),
  installPlugin: vi.fn(),
}));

const RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server";

const registry = {
  revision: 1,
  updatedAt: "2026-06-23T00:00:00Z",
  providers: [
    {
      id: "opendesign-agent-native",
      name: "OpenDesign 内置工具",
      kind: "native",
      status: "running",
    },
    {
      id: RFEM_PROVIDER_ID,
      name: "Dlubal RFEM",
      kind: "mcp",
      status: "stopped",
    },
  ],
  tools: [
    {
      name: "web_search",
      displayName: "网页搜索",
      provider: "opendesign-agent-native",
      kind: "native",
      category: "search",
      risk: "external_effect",
      enabled: false,
      interrupt: { required: false, allowedDecisions: [], description: "" },
      domain: "web",
      capability: "search",
      execution: "server",
    },
    {
      name: "dlubal_rfem_get_active_model_info",
      displayName: "读取当前模型",
      provider: RFEM_PROVIDER_ID,
      kind: "mcp",
      category: "read",
      risk: "read",
      enabled: true,
      interrupt: { required: false, allowedDecisions: [], description: "" },
      domain: "rfem",
      capability: "read",
      execution: "mcp",
    },
  ],
} satisfies ToolRegistrySnapshot;

const runtime = {
  version: 1,
  revision: 1,
  providers: [
    { providerId: "opendesign-agent-native", status: "running" },
    { providerId: RFEM_PROVIDER_ID, status: "stopped" },
  ],
  tools: [
    {
      toolName: "web_search",
      capabilityId: "web_search",
      providerId: "opendesign-agent-native",
      enabled: false,
      execution: "server",
    },
    {
      toolName: "dlubal_rfem_get_active_model_info",
      capabilityId: "rfem_software",
      providerId: RFEM_PROVIDER_ID,
      enabled: true,
      execution: "mcp",
    },
  ],
} satisfies ToolRuntimeStateSnapshot;

const enabledRuntime = {
  ...runtime,
  revision: 2,
  tools: runtime.tools.map((tool) =>
    tool.toolName === "web_search" ? { ...tool, enabled: true } : tool,
  ),
} satisfies ToolRuntimeStateSnapshot;

const history = [
  {
    id: "call-1",
    providerId: RFEM_PROVIDER_ID,
    toolName: "dlubal_rfem_get_active_model_info",
    status: "complete",
    startedAt: "2026-06-23T00:00:00Z",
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
  const manager = useCapabilityManager();
  const provider = manager.providerById(RFEM_PROVIDER_ID);
  const tools = manager.toolsByProvider("opendesign-agent-native");
  return (
    <div>
      <div>revision:{manager.runtimeState?.revision ?? "-"}</div>
      <div>enabled:{manager.enabledCount}</div>
      <div>history:{manager.history.length}</div>
      <div>catalog:{manager.catalog.length}</div>
      <div>provider:{provider?.status ?? "-"}</div>
      <div>native-tools:{tools.length}</div>
      <button
        type="button"
        onClick={() =>
          manager.setCapabilityEnabled(
            "opendesign-agent-native",
            "web_search",
            true,
          )
        }
      >
        enable search
      </button>
    </div>
  );
}

describe("CapabilityManagerProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getToolRegistry).mockResolvedValue(registry);
    vi.mocked(commands.getToolRuntimeState).mockResolvedValue(runtime);
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue(history);
    vi.mocked(commands.listPlugins).mockResolvedValue(catalog);
    vi.mocked(commands.setRuntimeToolEnabled).mockResolvedValue(enabledRuntime);
    vi.mocked(commands.startMcpServer).mockResolvedValue(registry);
    vi.mocked(commands.stopMcpServer).mockResolvedValue(registry);
    vi.mocked(commands.refreshMcpHealth).mockResolvedValue(registry);
    vi.mocked(commands.installPlugin).mockResolvedValue(registry);
  });

  it("loads registry, runtime state, catalog, and history", async () => {
    render(
      <CapabilityManagerProvider>
        <Harness />
      </CapabilityManagerProvider>,
    );

    expect(await screen.findByText("revision:1")).toBeInTheDocument();
    expect(screen.getByText("enabled:1")).toBeInTheDocument();
    expect(screen.getByText("history:1")).toBeInTheDocument();
    expect(screen.getByText("catalog:1")).toBeInTheDocument();
    expect(screen.getByText("provider:stopped")).toBeInTheDocument();
    expect(screen.getByText("native-tools:1")).toBeInTheDocument();
  });

  it("toggles capabilities through runtime state", async () => {
    const user = userEvent.setup();
    render(
      <CapabilityManagerProvider>
        <Harness />
      </CapabilityManagerProvider>,
    );
    await screen.findByText("enabled:1");

    await user.click(screen.getByRole("button", { name: "enable search" }));

    expect(commands.setRuntimeToolEnabled).toHaveBeenCalledWith(
      "opendesign-agent-native",
      "web_search",
      true,
    );
    expect(await screen.findByText("revision:2")).toBeInTheDocument();
    expect(screen.getByText("enabled:2")).toBeInTheDocument();
  });
});
