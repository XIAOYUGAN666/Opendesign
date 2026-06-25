import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PluginCatalogSidebar } from "../plugins/PluginCatalogSidebar";
import { PluginDetailsView } from "../plugins/PluginDetailsView";
import type { PluginCatalogEntry } from "../lib/pluginCatalog";
import type {
  CapabilityProviderItem,
  CapabilityToolItem,
} from "../lib/capabilityManager";
import type { ToolCallHistoryRecord } from "../lib/toolHistory";

const mocks = vi.hoisted(() => ({
  installProvider: vi.fn(),
  startProvider: vi.fn(),
  stopProvider: vi.fn(),
  refreshHealth: vi.fn(),
  setCapabilityEnabled: vi.fn(),
  catalog: [] as PluginCatalogEntry[],
  provider: null as CapabilityProviderItem | null,
  tools: [] as CapabilityToolItem[],
  history: [] as ToolCallHistoryRecord[],
  installingProviderId: null as string | null,
}));

const RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server";

vi.mock("@/capabilities/CapabilityManagerProvider", () => ({
  useCapabilityManager: () => ({
    catalog: mocks.catalog,
    providers: mocks.provider ? [mocks.provider] : [],
    tools: mocks.tools,
    history: mocks.history,
    isLoading: false,
    isMutating: false,
    installingProviderId: mocks.installingProviderId,
    error: null,
    enabledToolsCount: mocks.tools.filter((tool) => tool.enabled).length,
    approvalToolsCount: mocks.tools.filter((tool) => tool.interrupt.required).length,
    installProvider: mocks.installProvider,
    startProvider: mocks.startProvider,
    stopProvider: mocks.stopProvider,
    refreshHealth: mocks.refreshHealth,
    setCapabilityEnabled: mocks.setCapabilityEnabled,
    refreshHistory: vi.fn(),
    reload: vi.fn(),
    providerById: (providerId: string) =>
      mocks.provider?.id === providerId ? mocks.provider : null,
    toolsByProvider: (providerId: string) =>
      mocks.tools.filter((tool) => tool.provider === providerId),
  }),
}));

const rfemPlugin = (installState: "not_installed" | "installed") =>
  ({
    id: RFEM_PROVIDER_ID,
    name: "Dlubal RFEM",
    version: "0.2.0",
    description: "First-party MCP server for controlling RFEM.",
    kind: "mcp",
    installState,
  }) satisfies PluginCatalogEntry;

describe("plugin workspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.catalog = [rfemPlugin("not_installed")];
    mocks.provider = null;
    mocks.tools = [];
    mocks.history = [];
    mocks.installingProviderId = null;
  });

  it("shows installable plugins and installs the selected RFEM plugin", async () => {
    const user = userEvent.setup();
    render(
      <div>
        <PluginCatalogSidebar selectedPluginId={RFEM_PROVIDER_ID} onSelectPlugin={vi.fn()} />
        <PluginDetailsView pluginId={RFEM_PROVIDER_ID} />
      </div>,
    );

    expect(screen.getByRole("navigation", { name: "插件目录" })).toHaveTextContent(
      "Dlubal RFEM",
    );
    expect(screen.getAllByText("未安装").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "安装 Dlubal RFEM" }));

    expect(mocks.installProvider).toHaveBeenCalledWith(RFEM_PROVIDER_ID);
  });

  it("shows running provider operations, tool toggles, and recent calls", async () => {
    const user = userEvent.setup();
    mocks.catalog = [rfemPlugin("installed")];
    mocks.provider = {
      id: RFEM_PROVIDER_ID,
      name: "Dlubal RFEM",
      kind: "mcp",
      status: "running",
      endpoint: "http://127.0.0.1:8765/mcp",
      version: "0.2.0",
    };
    mocks.tools = [
      {
        name: "dlubal_rfem_health_check",
        displayName: "检查 RFEM 状态",
        provider: RFEM_PROVIDER_ID,
        kind: "mcp",
        category: "read",
        risk: "read",
        enabled: true,
        description: "Read health.",
        interrupt: { required: false, allowedDecisions: [], description: "" },
      },
    ];
    mocks.history = [
      {
        id: "call-1",
        providerId: RFEM_PROVIDER_ID,
        toolName: "dlubal_rfem_health_check",
        status: "complete",
        startedAt: "2026-06-22T00:00:00Z",
        durationMs: 12,
        risk: "read",
      },
    ];

    render(<PluginDetailsView pluginId={RFEM_PROVIDER_ID} />);

    expect(screen.getByRole("button", { name: "停止" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重新检查" })).toBeInTheDocument();
    expect(screen.getByText("http://127.0.0.1:8765/mcp")).toBeInTheDocument();
    expect(screen.getByText("检查 RFEM 状态")).toBeInTheDocument();
    expect(screen.getAllByText("dlubal_rfem_health_check").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "禁用 检查 RFEM 状态" }));
    expect(mocks.setCapabilityEnabled).toHaveBeenCalledWith(
      RFEM_PROVIDER_ID,
      "dlubal_rfem_health_check",
      false,
    );
  });
});
