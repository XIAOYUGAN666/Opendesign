import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  CapabilityManagerProvider,
  useCapabilityManager,
} from "../capabilities/CapabilityManagerProvider";
import type { CapabilityRegistrySnapshot } from "../lib/capabilityRegistry";
import type { PluginCatalogEntry } from "../lib/pluginCatalog";
import type { ToolCallHistoryRecord } from "../lib/toolRegistry";
import type { ToolRuntimeStateSnapshot } from "../lib/toolRuntimeState";
import * as commands from "../lib/commands";

vi.mock("../lib/commands", () => ({
  startAgentServer: vi.fn(),
  getCapabilityRegistry: vi.fn(),
  getToolRuntimeState: vi.fn(),
  setRuntimeToolEnabled: vi.fn(),
  installProvider: vi.fn(),
  startProvider: vi.fn(),
  stopProvider: vi.fn(),
  refreshProviderHealth: vi.fn(),
  listRecentToolCalls: vi.fn(),
  listPlugins: vi.fn(),
}));

const RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server";

const capabilityRegistry = {
  version: 1,
  capabilities: [
    {
      capabilityId: "web_search",
      providerId: "opendesign-system",
      domain: "web",
      resourceType: "external_web",
      actions: ["read"],
      risks: ["read"],
      execution: "server",
      displayName: "OpenDesign System",
      description: "Current web lookup capability.",
      profiles: {},
    },
    {
      capabilityId: "rfem_software",
      providerId: RFEM_PROVIDER_ID,
      domain: "engineering_software",
      resourceType: "desktop_software",
      actions: ["read", "update"],
      risks: ["read", "write"],
      execution: "mcp",
      displayName: "Dlubal RFEM",
      description: "RFEM software capability.",
      profiles: {},
    },
  ],
} satisfies CapabilityRegistrySnapshot;

const runtime = {
  version: 1,
  revision: 1,
  providers: [
    { providerId: "opendesign-system", status: "running" },
    { providerId: RFEM_PROVIDER_ID, status: "stopped" },
  ],
  tools: [
    {
      toolName: "web_search",
      capabilityId: "web_search",
      providerId: "opendesign-system",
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
  const tools = manager.toolsByProvider("opendesign-system");
  return (
    <div>
      <div>registry-version:{manager.capabilityRegistry?.version ?? "-"}</div>
      <div>revision:{manager.runtimeState?.revision ?? "-"}</div>
      <div>enabled:{manager.enabledCount}</div>
      <div>history:{manager.history.length}</div>
      <div>catalog:{manager.catalog.length}</div>
      <div>provider:{provider?.status ?? "-"}</div>
      <div>system-tools:{tools.length}</div>
      <button
        type="button"
        onClick={() =>
          manager.setCapabilityEnabled("opendesign-system", "web_search", true)
        }
      >
        enable search
      </button>
      <button
        type="button"
        onClick={() => manager.installProvider(RFEM_PROVIDER_ID)}
      >
        install rfem
      </button>
    </div>
  );
}

describe("CapabilityManagerProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getCapabilityRegistry).mockResolvedValue(capabilityRegistry);
    vi.mocked(commands.getToolRuntimeState).mockResolvedValue(runtime);
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue(history);
    vi.mocked(commands.listPlugins).mockResolvedValue(catalog);
    vi.mocked(commands.setRuntimeToolEnabled).mockResolvedValue(enabledRuntime);
    vi.mocked(commands.installProvider).mockResolvedValue(undefined);
    vi.mocked(commands.startProvider).mockResolvedValue(undefined);
    vi.mocked(commands.stopProvider).mockResolvedValue(undefined);
    vi.mocked(commands.refreshProviderHealth).mockResolvedValue(undefined);
  });

  it("loads capability registry, runtime state, catalog, and history", async () => {
    render(
      <CapabilityManagerProvider>
        <Harness />
      </CapabilityManagerProvider>,
    );

    expect(await screen.findByText("registry-version:1")).toBeInTheDocument();
    expect(screen.getByText("revision:1")).toBeInTheDocument();
    expect(screen.getByText("enabled:1")).toBeInTheDocument();
    expect(screen.getByText("history:1")).toBeInTheDocument();
    expect(screen.getByText("catalog:1")).toBeInTheDocument();
    expect(screen.getByText("provider:stopped")).toBeInTheDocument();
    expect(screen.getByText("system-tools:1")).toBeInTheDocument();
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
      "opendesign-system",
      "web_search",
      true,
    );
    expect(await screen.findByText("revision:2")).toBeInTheDocument();
    expect(screen.getByText("enabled:2")).toBeInTheDocument();
  });

  it("uses generic provider commands and refreshes governance state", async () => {
    const user = userEvent.setup();
    render(
      <CapabilityManagerProvider>
        <Harness />
      </CapabilityManagerProvider>,
    );
    await screen.findByText("registry-version:1");

    await user.click(screen.getByRole("button", { name: "install rfem" }));

    expect(commands.installProvider).toHaveBeenCalledWith(RFEM_PROVIDER_ID);
    expect(commands.getCapabilityRegistry).toHaveBeenCalledTimes(2);
    expect(commands.getToolRuntimeState).toHaveBeenCalledTimes(2);
  });
});
