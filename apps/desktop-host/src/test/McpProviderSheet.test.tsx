import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { McpProviderSheet } from "../mcp/McpProviderSheet";
import {
  RFEM_PROVIDER_ID,
  ToolRegistryProvider,
} from "../mcp/ToolRegistryProvider";
import type {
  ToolCallHistoryRecord,
  ToolRegistrySnapshot,
} from "../lib/toolRegistry";
import * as commands from "../lib/commands";

vi.mock("../lib/commands", () => ({
  startAgentServer: vi.fn(),
  getToolRegistry: vi.fn(),
  startMcpServer: vi.fn(),
  stopMcpServer: vi.fn(),
  refreshMcpHealth: vi.fn(),
  setMcpToolEnabled: vi.fn(),
  listRecentToolCalls: vi.fn(),
}));

const registry: ToolRegistrySnapshot = {
  revision: 8,
  updatedAt: "2026-06-21T00:00:00Z",
  providers: [
    {
      id: RFEM_PROVIDER_ID,
      name: "Dlubal RFEM",
      kind: "mcp",
      status: "error",
      version: "0.2.0",
      description: "RFEM provider",
      error: "Set DLUBAL_RFEM_API_KEY in apps/agent-server/.env and retry",
    },
  ],
  tools: [
    {
      name: "dlubal_rfem.get_active_model_info",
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
      name: "dlubal_rfem.run_rfem_script",
      displayName: "执行 RFEM 脚本",
      provider: RFEM_PROVIDER_ID,
      kind: "mcp",
      category: "execute",
      risk: "execute",
      enabled: false,
      description: "Execute RFEM script.",
      source: "manifest",
      interrupt: {
        required: true,
        allowedDecisions: ["approve", "reject"],
        description: "确认执行 RFEM 脚本",
      },
    },
  ],
};

const history: ToolCallHistoryRecord[] = [
  {
    id: "call-1",
    providerId: RFEM_PROVIDER_ID,
    toolName: "dlubal_rfem.get_active_model_info",
    status: "complete",
    startedAt: "2026-06-21T00:00:00Z",
    durationMs: 12,
    risk: "read",
  },
  {
    id: "call-2",
    providerId: RFEM_PROVIDER_ID,
    toolName: "dlubal_rfem.run_rfem_script",
    status: "error",
    startedAt: "2026-06-21T00:01:00Z",
    durationMs: 40,
    risk: "execute",
    error: "ScriptExecutionError",
  },
];

describe("McpProviderSheet", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getToolRegistry).mockResolvedValue(registry);
    vi.mocked(commands.startMcpServer).mockResolvedValue({
      ...registry,
      providers: [{ ...registry.providers[0], status: "running", error: undefined }],
    });
    vi.mocked(commands.stopMcpServer).mockResolvedValue(registry);
    vi.mocked(commands.refreshMcpHealth).mockResolvedValue(registry);
    vi.mocked(commands.setMcpToolEnabled).mockResolvedValue(registry);
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue(history);
  });

  it("shows provider details, tools, safe errors, and recent calls", async () => {
    render(
      <ToolRegistryProvider>
        <McpProviderSheet
          open
          providerId={RFEM_PROVIDER_ID}
          onOpenChange={vi.fn()}
        />
      </ToolRegistryProvider>,
    );

    expect(await screen.findByRole("heading", { name: "Dlubal RFEM" })).toBeInTheDocument();
    expect(screen.getByText("0.2.0")).toBeInTheDocument();
    expect(screen.getByText(/DLUBAL_RFEM_API_KEY/)).toBeInTheDocument();
    expect(screen.getByText("读取当前模型")).toBeInTheDocument();
    expect(screen.getByText("执行 RFEM 脚本")).toBeInTheDocument();
    expect(screen.getByText("最近调用")).toBeInTheDocument();
    expect(screen.getAllByText("dlubal_rfem.get_active_model_info").length).toBeGreaterThan(0);
    expect(screen.getByText("ScriptExecutionError")).toBeInTheDocument();
  });

  it("can start the fixed provider and toggle tools from details", async () => {
    const user = userEvent.setup();
    render(
      <ToolRegistryProvider>
        <McpProviderSheet
          open
          providerId={RFEM_PROVIDER_ID}
          onOpenChange={vi.fn()}
        />
      </ToolRegistryProvider>,
    );

    await user.click(await screen.findByRole("button", { name: "重试启动" }));
    expect(commands.startMcpServer).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    await user.click(screen.getByRole("button", { name: "启用 执行 RFEM 脚本" }));
    expect(commands.setMcpToolEnabled).toHaveBeenCalledWith(
      RFEM_PROVIDER_ID,
      "dlubal_rfem.run_rfem_script",
      true,
    );
  });
});
