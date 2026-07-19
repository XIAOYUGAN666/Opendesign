import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PluginCatalogSidebar } from "../plugins/PluginCatalogSidebar";
import { PluginDetailsView } from "../plugins/PluginDetailsView";
import type { McpVisibleTool, PluginCatalogEntry } from "../lib/pluginCatalog";
import type {
  McpServerItem,
  McpServerStatus,
} from "../mcp/McpServerManagerProvider";

const mocks = vi.hoisted(() => ({
  installServer: vi.fn(),
  uninstallServer: vi.fn(),
  startServer: vi.fn(),
  stopServer: vi.fn(),
  refreshHealth: vi.fn(),
  catalog: [] as PluginCatalogEntry[],
  server: null as McpServerItem | null,
  visibleTools: [] as McpVisibleTool[],
  mutatingServerId: null as string | null,
  refreshTools: vi.fn(),
  setToolPolicy: vi.fn(),
  logs: [] as {
    serverId: string;
    timestamp: string;
    sequence: number;
    stream: "stdout" | "stderr" | "lifecycle";
    message: string;
  }[],
  refreshLogs: vi.fn(),
  clearLogs: vi.fn(),
}));

const RFEM_SERVER_ID = "dlubal-rfem-mcp_server";

vi.mock("@/mcp/McpServerManagerProvider", () => ({
  useMcpServerManager: () => ({
    catalog: mocks.catalog,
    isLoading: false,
    isMutating: Boolean(mocks.mutatingServerId),
    mutatingServerId: mocks.mutatingServerId,
    error: null,
    installServer: mocks.installServer,
    uninstallServer: mocks.uninstallServer,
    startServer: mocks.startServer,
    stopServer: mocks.stopServer,
    refreshHealth: mocks.refreshHealth,
    visibleToolsForServer: () => mocks.visibleTools,
    logsForServer: () => mocks.logs,
    refreshLogs: mocks.refreshLogs,
    clearLogs: mocks.clearLogs,
    refreshTools: mocks.refreshTools,
    toolPolicyAvailable: true,
    toolPolicyForServer: () => undefined,
    isToolPolicyChangeDisabled: () => false,
    setToolPolicy: mocks.setToolPolicy,
    reload: vi.fn(),
    serverById: (serverId: string) =>
      mocks.server?.serverId === serverId ? mocks.server : null,
    statusForPlugin: (plugin: PluginCatalogEntry): McpServerStatus =>
      mocks.server?.serverId === plugin.id
        ? mocks.server.status
        : plugin.installState === "installed"
          ? "stopped"
          : "not_installed",
  }),
}));

const rfemPlugin = (installState: "not_installed" | "installed") =>
  ({
    id: RFEM_SERVER_ID,
    name: "Dlubal RFEM",
    version: "0.2.0",
    description: "First-party MCP server for controlling RFEM.",
    kind: "mcp",
    installState,
  }) satisfies PluginCatalogEntry;

describe("connector workspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.catalog = [rfemPlugin("not_installed")];
    mocks.server = null;
    mocks.visibleTools = [];
    mocks.logs = [];
    mocks.mutatingServerId = null;
  });

  it("shows installable connectors and installs the selected RFEM MCP server", async () => {
    const user = userEvent.setup();
    render(
      <div>
        <PluginCatalogSidebar selectedPluginId={RFEM_SERVER_ID} onSelectPlugin={vi.fn()} />
        <PluginDetailsView pluginId={RFEM_SERVER_ID} />
      </div>,
    );

    expect(screen.getByRole("navigation", { name: "连接器目录" })).toHaveTextContent(
      "Dlubal RFEM",
    );
    expect(screen.getAllByText("未安装").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "安装 Dlubal RFEM" }));

    expect(mocks.installServer).toHaveBeenCalledWith(RFEM_SERVER_ID);
  });

  it("shows running MCP server operations", async () => {
    mocks.catalog = [rfemPlugin("installed")];
    mocks.server = {
      serverId: RFEM_SERVER_ID,
      status: "running",
      url: "http://127.0.0.1:8765/mcp",
    };

    render(<PluginDetailsView pluginId={RFEM_SERVER_ID} />);

    expect(screen.getByRole("button", { name: "停止" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重新检查" })).toBeInTheDocument();
    expect(screen.getByText("http://127.0.0.1:8765/mcp")).toBeInTheDocument();
  });

  it("shows all MCP tools with Claude-aligned approval choices", async () => {
    const user = userEvent.setup();
    mocks.catalog = [rfemPlugin("installed")];
    mocks.server = {
      serverId: RFEM_SERVER_ID,
      status: "running",
      url: "http://127.0.0.1:8765/mcp",
    };
    mocks.visibleTools = [
      {
        key: "tool:health_check",
        name: "health_check",
        title: "Read RFEM health",
        description: "Read MCP server and RFEM connection health.",
        tags: ["rfem", "read", "health"],
        enabled: true,
        annotations: { readOnlyHint: true },
      },
      {
        key: "tool:run_rfem_script",
        name: "run_rfem_script",
        title: "Run RFEM script",
        description: "Execute validated Python with app, rfem, and math.",
        tags: ["rfem", "execute", "script", "destructive"],
        enabled: false,
        annotations: { readOnlyHint: false, destructiveHint: true },
      },
    ];

    render(<PluginDetailsView pluginId={RFEM_SERVER_ID} />);

    expect(screen.getByRole("heading", { name: "MCP 工具" })).toBeInTheDocument();
    expect(screen.getByText("Read RFEM health")).toBeInTheDocument();
    expect(screen.getByText("Run RFEM script")).toBeInTheDocument();

    expect(
      screen.getByRole("radio", { name: "health_check：始终允许" }),
    ).toHaveAttribute("aria-checked", "true");
    expect(
      screen.getByRole("radio", { name: "run_rfem_script：阻止" }),
    ).toHaveAttribute("aria-checked", "true");

    await user.click(screen.getByRole("radio", { name: "health_check：询问" }));

    expect(mocks.setToolPolicy).toHaveBeenLastCalledWith(
      RFEM_SERVER_ID,
      "health_check",
      "ask",
    );

    const alwaysAllow = screen.getByRole("radio", {
      name: "health_check：始终允许",
    });
    alwaysAllow.focus();
    await user.keyboard("{ArrowRight}");

    expect(mocks.setToolPolicy).toHaveBeenCalledTimes(2);
    expect(mocks.setToolPolicy).toHaveBeenLastCalledWith(
      RFEM_SERVER_ID,
      "health_check",
      "ask",
    );
  });

  it("shows MCP server runtime logs and clears them", async () => {
    const user = userEvent.setup();
    mocks.catalog = [rfemPlugin("installed")];
    mocks.server = {
      serverId: RFEM_SERVER_ID,
      status: "running",
      url: "http://127.0.0.1:8765/mcp",
    };
    mocks.logs = [
      {
        serverId: RFEM_SERVER_ID,
        timestamp: "2026-07-06T12:00:00Z",
        sequence: 1,
        stream: "lifecycle",
        message: "starting dlubal-rfem-mcp_server",
      },
      {
        serverId: RFEM_SERVER_ID,
        timestamp: "2026-07-06T12:00:01Z",
        sequence: 2,
        stream: "stdout",
        message: "FastMCP server ready",
      },
    ];

    render(<PluginDetailsView pluginId={RFEM_SERVER_ID} />);

    expect(screen.getByRole("heading", { name: "运行日志" })).toBeInTheDocument();
    expect(screen.getByText(/starting dlubal-rfem-mcp_server/)).toBeInTheDocument();
    expect(screen.getByText(/FastMCP server ready/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "清空日志" }));

    expect(mocks.clearLogs).toHaveBeenCalledWith(RFEM_SERVER_ID);
  });
});
