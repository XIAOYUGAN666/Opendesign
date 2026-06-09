import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AppNav from "../features/chat/components/AppNav";
import type { McpConnector } from "../features/connectors/api";
import ConnectorsPage from "../features/connectors/pages/ConnectorsPage";
import { jsonResponse } from "./chat-harness";

const rfemConnector: McpConnector = {
  id: "rfem",
  display_name: "RFEM 6",
  vendor: "Dlubal",
  user_scope: true,
  enabled: false,
  status: "dependency_missing",
  running: false,
  pid: null,
  url: "http://127.0.0.1:8000/mcp",
  host: "127.0.0.1",
  port: 8000,
  transport: "http",
  module: "app.integrations.dlubal.rfem_mcp_server",
  python: "D:\\AI\\Opendesign\\.run\\venvs\\rfem-mcp\\Scripts\\python.exe",
  key_name: "default",
  enable_script_tool: false,
  requirements_path: "D:\\AI\\Opendesign\\backend\\requirements-rfem.txt",
  dependency_status: {
    ok: false,
    python_exists: false,
    requirements_exists: true,
    install_command:
      "D:\\AI\\Opendesign\\.run\\venvs\\rfem-mcp\\Scripts\\python.exe -m pip install -r D:\\AI\\Opendesign\\backend\\requirements-rfem.txt",
  },
  secret: {
    configured: false,
    key_name: "default",
    config_path:
      "D:\\AI\\Opendesign\\.run\\venvs\\rfem-mcp\\Lib\\site-packages\\dlubal\\api\\config.ini",
  },
  last_error: null,
};

function mockConnectorFetch(initialConnector: McpConnector = rfemConnector) {
  let connector = initialConnector;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";

    if (url.endsWith("/api/mcp/connectors") && method === "GET") {
      return jsonResponse({ items: [connector] });
    }

    if (url.endsWith("/api/mcp/connectors/rfem/secrets") && method === "POST") {
      connector = {
        ...connector,
        key_name: "opendesign",
        secret: {
          configured: true,
          key_name: "opendesign",
          config_path: connector.secret.config_path,
        },
      };
      return jsonResponse(connector.secret);
    }

    if (url.endsWith("/api/mcp/connectors/rfem/enable") && method === "POST") {
      connector = { ...connector, enabled: true, status: "enabled" };
      return jsonResponse(connector);
    }

    if (url.endsWith("/api/mcp/connectors/rfem/start") && method === "POST") {
      connector = { ...connector, running: true, status: "running", pid: 4321 };
      return jsonResponse(connector);
    }

    if (url.endsWith("/api/mcp/connectors/rfem/tools") && method === "GET") {
      return jsonResponse({
        items: [
          {
            name: "mcp__rfem__health_check",
            mcp_tool_name: "health_check",
            risk_level: "read",
            read_only: true,
            requires_confirmation: false,
          },
        ],
      });
    }

    throw new Error(`Unexpected request: ${method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("MCP connectors UI", () => {
  beforeEach(() => {
    mockConnectorFetch();
  });

  it("shows the connectors navigation item to normal users", () => {
    render(<AppNav role="user" currentPath="/connectors" />);

    const appNav = screen.getByRole("navigation", { name: "OpenDesign 工作台导航" });
    expect(appNav).toBeInTheDocument();
    expect(within(appNav).getByTestId("app-nav-brand-logo")).toBeInTheDocument();
    expect(within(appNav).queryByText("OD")).toBeNull();
    expect(within(appNav).queryByText("本地 Agent 工作台")).toBeNull();
    expect(screen.getByRole("link", { name: "助手会话" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "连接器" })).toHaveAttribute("href", "/connectors");
    expect(screen.getByRole("link", { name: "连接器" })).toHaveAttribute("aria-current", "page");
    expect(screen.queryByRole("link", { name: "管理员" })).toBeNull();
  });

  it("renders RFEM connector status and disables start when dependencies are missing", async () => {
    render(<ConnectorsPage />);

    expect(screen.getByRole("heading", { name: "连接器" })).toBeInTheDocument();
    expect(screen.queryByText(/Claude Desktop/)).toBeNull();
    expect(screen.getByText("已安装连接器")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "RFEM 6" })).toBeInTheDocument();
    expect(screen.getAllByText("依赖缺失")).not.toHaveLength(0);
    expect(screen.getByText(rfemConnector.dependency_status.install_command)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "启动服务" })).toBeDisabled();
  });

  it("saves an API key without rendering the raw secret afterward", async () => {
    const fetchMock = mockConnectorFetch();
    render(<ConnectorsPage />);

    fireEvent.change(await screen.findByLabelText("Key name"), {
      target: { value: "opendesign" },
    });
    fireEvent.change(screen.getByLabelText("API key"), {
      target: { value: "REAL-DLUBAL-KEY" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存密钥" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/mcp/connectors/rfem/secrets",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            key_name: "opendesign",
            api_key: "REAL-DLUBAL-KEY",
          }),
        }),
      );
    });
    expect(await screen.findAllByText("密钥已配置")).not.toHaveLength(0);
    expect(screen.queryByDisplayValue("REAL-DLUBAL-KEY")).toBeNull();
    expect(document.body.textContent).not.toContain("REAL-DLUBAL-KEY");
  });

  it("enables, starts, and lists discovered tools for a ready connector", async () => {
    const fetchMock = mockConnectorFetch({
      ...rfemConnector,
      status: "disabled",
      dependency_status: {
        ...rfemConnector.dependency_status,
        ok: true,
        python_exists: true,
      },
    });
    render(<ConnectorsPage />);

    fireEvent.click(await screen.findByRole("button", { name: "启用" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/mcp/connectors/rfem/enable",
        expect.objectContaining({ method: "POST" }),
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "启动服务" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/mcp/connectors/rfem/start",
        expect.objectContaining({ method: "POST" }),
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "发现工具" }));
    expect(await screen.findByText("health_check")).toBeInTheDocument();
  });

  it("keeps engineering details in the selected connector detail area", async () => {
    render(<ConnectorsPage />);

    expect(await screen.findByRole("button", { name: /RFEM 6/ })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(screen.getByRole("heading", { name: "连接状态" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "认证" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "工具访问" })).toBeInTheDocument();
    expect(screen.getByText("保存位置")).toBeInTheDocument();
  });
});
