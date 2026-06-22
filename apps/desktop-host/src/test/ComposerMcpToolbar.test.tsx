import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ComposerMcpToolbar } from "../mcp/ComposerMcpToolbar";
import {
  RFEM_PROVIDER_ID,
  ToolRegistryProvider,
} from "../mcp/ToolRegistryProvider";
import type { ToolRegistrySnapshot } from "../lib/toolRegistry";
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

const snapshot = (
  provider: Partial<ToolRegistrySnapshot["providers"][number]> = {},
): ToolRegistrySnapshot => ({
  revision: 1,
  updatedAt: "2026-06-21T00:00:00Z",
  providers: [
    {
      id: RFEM_PROVIDER_ID,
      name: "Dlubal RFEM",
      kind: "mcp",
      status: "stopped",
      version: "0.2.0",
      ...provider,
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
});

function renderToolbar(onOpenDetails = vi.fn()) {
  return render(
    <ToolRegistryProvider>
      <ComposerMcpToolbar onOpenDetails={onOpenDetails} />
    </ToolRegistryProvider>,
  );
}

describe("ComposerMcpToolbar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(commands.startAgentServer).mockResolvedValue(undefined);
    vi.mocked(commands.getToolRegistry).mockResolvedValue(snapshot());
    vi.mocked(commands.startMcpServer).mockResolvedValue(
      snapshot({
        status: "running",
        endpoint: "http://127.0.0.1:8765/mcp",
      }),
    );
    vi.mocked(commands.stopMcpServer).mockResolvedValue(snapshot());
    vi.mocked(commands.refreshMcpHealth).mockResolvedValue(snapshot());
    vi.mocked(commands.setMcpToolEnabled).mockResolvedValue(
      snapshot({ status: "stopped" }),
    );
    vi.mocked(commands.listRecentToolCalls).mockResolvedValue([]);
  });

  it("renders the composer toolbar entry with RFEM status and enabled tool count", async () => {
    const { container } = renderToolbar();

    const trigger = await screen.findByRole("button", { name: /MCP 工具状态/ });
    const toolbar = container.querySelector('[data-slot="composer-mcp-toolbar"]');

    expect(toolbar).toBeInTheDocument();
    expect(toolbar).not.toHaveClass("border-t");
    expect(trigger).toHaveTextContent("RFEM");
    expect(trigger).toHaveTextContent("未运行");
    expect(trigger).toHaveTextContent("2/2");
  });

  it("opens a popover with provider actions and searchable tool inventory", async () => {
    const user = userEvent.setup();
    renderToolbar();

    await user.click(await screen.findByRole("button", { name: /MCP 工具状态/ }));

    expect(await screen.findByRole("heading", { name: "Dlubal RFEM" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "启动" })).toBeInTheDocument();
    expect(screen.getByPlaceholderText("搜索 RFEM 工具")).toBeInTheDocument();
    expect(screen.getByText("读取当前模型")).toBeInTheDocument();
    expect(screen.getByText("执行 RFEM 脚本")).toBeInTheDocument();
    expect(screen.getByText("需要确认")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("搜索 RFEM 工具"), "脚本");
    expect(screen.getByDisplayValue("脚本")).toBeInTheDocument();
  });

  it("starts the fixed provider and toggles individual tools", async () => {
    const user = userEvent.setup();
    renderToolbar();
    await user.click(await screen.findByRole("button", { name: /MCP 工具状态/ }));

    await user.click(screen.getByRole("button", { name: "启动" }));
    expect(commands.startMcpServer).toHaveBeenCalledWith(RFEM_PROVIDER_ID);

    const scriptTool = screen.getByRole("listitem", { name: /执行 RFEM 脚本/ });
    await user.click(within(scriptTool).getByRole("button", { name: "禁用 执行 RFEM 脚本" }));
    expect(commands.setMcpToolEnabled).toHaveBeenCalledWith(
      RFEM_PROVIDER_ID,
      "dlubal_rfem_run_rfem_script",
      false,
    );
  });

  it("shows running actions, errors, and forwards the details action", async () => {
    const user = userEvent.setup();
    const onOpenDetails = vi.fn();
    vi.mocked(commands.getToolRegistry).mockResolvedValueOnce(
      snapshot({
        status: "error",
        error: "Set DLUBAL_RFEM_API_KEY in apps/agent-server/.env and retry",
      }),
    );
    renderToolbar(onOpenDetails);

    await user.click(await screen.findByRole("button", { name: /MCP 工具状态/ }));
    expect(screen.getAllByText("连接错误").length).toBeGreaterThan(0);
    expect(screen.getByText(/DLUBAL_RFEM_API_KEY/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "进入详情" }));
    expect(onOpenDetails).toHaveBeenCalledWith(RFEM_PROVIDER_ID);
  });
});
