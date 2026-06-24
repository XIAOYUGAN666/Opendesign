import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  ToolRegistryProvider,
  useToolRegistry,
} from "../tools/ToolRegistryProvider";
import type { PluginCatalogEntry } from "../lib/pluginCatalog";
import type {
  ToolCallHistoryRecord,
  ToolRegistrySnapshot,
} from "../lib/toolRegistry";
import type { CapabilityRegistrySnapshot } from "../lib/capabilityRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";
import * as commands from "../lib/commands";

vi.mock("../lib/commands", () => ({
  startAgentServer: vi.fn(),
  getCapabilityRegistry: vi.fn(),
  getToolRegistry: vi.fn(),
  startMcpServer: vi.fn(),
  stopMcpServer: vi.fn(),
  refreshMcpHealth: vi.fn(),
  installProvider: vi.fn(),
  startProvider: vi.fn(),
  stopProvider: vi.fn(),
  refreshProviderHealth: vi.fn(),
  getToolRuntimeState: vi.fn(),
  setRuntimeToolEnabled: vi.fn(),
  listRecentToolCalls: vi.fn(),
  listPlugins: vi.fn(),
  installPlugin: vi.fn(),
}));

const RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server";

const capabilityRegistry = {
  version: 1,
  capabilities: [
    {
      capabilityId: "web_search",
      providerId: "opendesign-agent-native",
      domain: "web",
      resourceType: "external_web",
      actions: ["read"],
      risks: ["external_effect"],
      execution: "server",
      displayName: "OpenDesign 内置工具",
      profiles: {},
    },
    {
      capabilityId: "rfem_software",
      providerId: RFEM_PROVIDER_ID,
      domain: "engineering_software",
      resourceType: "desktop_software",
      actions: ["read"],
      risks: ["read"],
      execution: "mcp",
      displayName: "Dlubal RFEM",
      profiles: {},
    },
  ],
} satisfies CapabilityRegistrySnapshot;

const baseSnapshot = (overrides: Partial<ToolRegistrySnapshot> = {}) =>
  ({
    revision: 1,
    updatedAt: "2026-06-21T00:00:00Z",
    providers: [
      {
        id: "opendesign-agent-native",
        name: "OpenDesign 内置工具",
        kind: "native",
        status: "running",
        reloadPolicy: "dynamic_filter",
      },
      {
        id: RFEM_PROVIDER_ID,
        name: "Dlubal RFEM",
        kind: "mcp",
        status: "stopped",
        version: "0.2.0",
        sessionMode: "stateful",
      },
    ],
    tools: [
      {
        name: "web_search",
        displayName: "网页搜索",
        provider: "opendesign-agent-native",
        kind: "native",
        risk: "external_effect",
        enabled: false,
        interrupt: { required: false, allowedDecisions: [], description: "" },
        execution: "server",
      },
      {
        name: "dlubal_rfem_get_active_model_info",
        displayName: "读取当前模型",
        provider: RFEM_PROVIDER_ID,
        kind: "mcp",
        risk: "read",
        enabled: true,
        interrupt: { required: false, allowedDecisions: [], description: "" },
        execution: "mcp",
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

const runtimeSnapshot = (overrides: Partial<ToolRuntimeStateSnapshot> = {}) =>
  ({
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
        enabled: true,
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
    ...overrides,
  }) satisfies ToolRuntimeStateSnapshot;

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
  const rfemProvider = registry.providerById(RFEM_PROVIDER_ID);
  const rfemTools = registry.toolsByProvider(RFEM_PROVIDER_ID);
  return (
    <div>
      <div>revision:{registry.registry?.revision ?? "-"}</div>
      <div>provider:{rfemProvider?.status ?? "-"}</div>
      <div>providers:{registry.providers.length}</div>
      <div>tools:{registry.enabledToolsCount}/{registry.tools.length}</div>
      <div>rfem-tools:{rfemTools.length}</div>
      <div>history:{registry.history.length}</div>
      <button type="button" onClick={() => registry.startProvider(RFEM_PROVIDER_ID)}>
        start
      </button>
      <button type="button" onClick={() => registry.stopProvider(RFEM_PROVIDER_ID)}>
        stop
      </button>
      <button type="button" onClick={() => registry.refreshHealth(RFEM_PROVIDER_ID)}>
        refresh
      </button>
      <button
        type="button"
        onClick={() =>
          registry.setToolEnabled("opendesign-agent-native", "web_search", true)
        }
      >
        enable search
      </button>
    </div>
  );
}

describe("ToolRegistryProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getCapabilityRegistry).mockResolvedValue(capabilityRegistry);
    vi.mocked(commands.getToolRegistry).mockResolvedValue(baseSnapshot());
    vi.mocked(commands.getToolRuntimeState).mockResolvedValue(runtimeSnapshot());
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue(history);
    vi.mocked(commands.listPlugins).mockResolvedValue(catalog);
    vi.mocked(commands.installProvider).mockResolvedValue(undefined);
    vi.mocked(commands.startProvider).mockResolvedValue(undefined);
    vi.mocked(commands.stopProvider).mockResolvedValue(undefined);
    vi.mocked(commands.refreshProviderHealth).mockResolvedValue(undefined);
    vi.mocked(commands.startMcpServer).mockResolvedValue(
      baseSnapshot({
        revision: 2,
        providers: [
          ...baseSnapshot().providers.filter((provider) => provider.kind !== "mcp"),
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
    vi.mocked(commands.stopMcpServer).mockResolvedValue(baseSnapshot({ revision: 3 }));
    vi.mocked(commands.refreshMcpHealth).mockResolvedValue(baseSnapshot({ revision: 4 }));
    vi.mocked(commands.setRuntimeToolEnabled).mockResolvedValue(
      runtimeSnapshot({ revision: 5 }),
    );
    vi.mocked(commands.installPlugin).mockResolvedValue(baseSnapshot({ revision: 6 }));
  });

  it("loads registry, catalog, and history on mount", async () => {
    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );

    expect(await screen.findByText("revision:1")).toBeInTheDocument();
    expect(screen.getByText("provider:stopped")).toBeInTheDocument();
    expect(screen.getByText("providers:2")).toBeInTheDocument();
    expect(screen.getByText("tools:2/2")).toBeInTheDocument();
    expect(screen.getByText("rfem-tools:1")).toBeInTheDocument();
    expect(screen.getByText("history:1")).toBeInTheDocument();
  });

  it("starts, stops, refreshes, and toggles tools by provider id", async () => {
    const user = userEvent.setup();
    vi.mocked(commands.getToolRuntimeState)
      .mockResolvedValueOnce(runtimeSnapshot())
      .mockResolvedValueOnce(
        runtimeSnapshot({
          revision: 2,
          providers: [
            { providerId: "opendesign-agent-native", status: "running" },
            { providerId: RFEM_PROVIDER_ID, status: "running" },
          ],
        }),
      )
      .mockResolvedValueOnce(runtimeSnapshot({ revision: 3 }))
      .mockResolvedValueOnce(runtimeSnapshot({ revision: 4 }));
    render(
      <ToolRegistryProvider>
        <Harness />
      </ToolRegistryProvider>,
    );
    await screen.findByText("revision:1");

    await user.click(screen.getByRole("button", { name: "start" }));
    expect(commands.startProvider).toHaveBeenCalledWith(RFEM_PROVIDER_ID);
    expect(await screen.findByText("revision:2")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "stop" }));
    expect(commands.stopProvider).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    await user.click(screen.getByRole("button", { name: "refresh" }));
    expect(commands.refreshProviderHealth).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    await user.click(screen.getByRole("button", { name: "enable search" }));
    expect(commands.setRuntimeToolEnabled).toHaveBeenCalledWith(
      "opendesign-agent-native",
      "web_search",
      true,
    );
  });
});
