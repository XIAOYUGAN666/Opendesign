import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AppNav from "../features/chat/components/AppNav";
import type { McpCapabilityCatalog, McpConnector } from "../features/connectors/types";
import ConnectorsPage from "../features/connectors/pages/ConnectorsPage";
import { jsonResponse } from "./chat-harness";

const mockConnector: McpConnector = {
  connector_id: "mock",
  display_name: "Mock MCP",
  vendor: "OpenDesign",
  runtime_type: "local_http",
  transport: "streamable-http",
  auth_modes: ["none"],
  profiles: ["read_only", "model_editing"],
  display: {
    icon: "flask",
    category: "testing",
    description: "Stable test connector",
  },
  status: {
    connector_id: "mock",
    ready: true,
    running: true,
    auth_required: false,
    status: "running",
  },
  capability_counts: { tools: 3, resources: 1, prompts: 1 },
};

const mockCatalog: McpCapabilityCatalog = {
  tools: [
    {
      type: "tool",
      connector_id: "mock",
      name: "search_catalog",
      canonical_name: "mcp__mock__search_catalog",
      description: "Search the mock design catalog.",
      input_schema: { type: "object" },
      risk_level: "read",
      requires_confirmation: false,
      enabled_by_default: true,
      display: { title: "搜索 Mock 目录", renderer_key: "mock.search_catalog" },
    },
    {
      type: "tool",
      connector_id: "mock",
      name: "create_component",
      canonical_name: "mcp__mock__create_component",
      description: "Create a mock component.",
      input_schema: { type: "object" },
      risk_level: "high",
      requires_confirmation: true,
      enabled_by_default: false,
      display: { title: "创建 Mock 构件", renderer_key: "mock.create_component" },
    },
  ],
  resources: [{ connector_id: "mock", name: "mock://catalog", description: "Mock catalog" }],
  prompts: [{ connector_id: "mock", name: "mock_design_brief", description: "Brief" }],
};

function mockConnectorFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";

    if (url.endsWith("/api/mcp/connectors") && method === "GET") {
      return jsonResponse({ catalog_revision: "test-revision", items: [mockConnector] });
    }

    if (url.endsWith("/api/mcp/connectors/mock/capabilities") && method === "GET") {
      return jsonResponse(mockCatalog);
    }

    if (url.endsWith("/api/mcp/connectors/mock/start") && method === "POST") {
      return jsonResponse({ ...mockConnector.status, status: "running_discovering" });
    }

    if (url.endsWith("/api/mcp/connectors/mock/stop") && method === "POST") {
      return jsonResponse({ ...mockConnector.status, running: false, status: "stopped" });
    }

    if (url.endsWith("/api/mcp/connectors/mock/discover") && method === "POST") {
      return jsonResponse(mockCatalog);
    }

    if (url.endsWith("/api/mcp/connectors/mock/logs?lines=200") && method === "GET") {
      return jsonResponse({
        connector_id: "mock",
        server_log: ["server line"],
        runtime_log: ["runtime line"],
      });
    }

    throw new Error(`Unexpected request: ${method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function rfemConnector(authRequired = true): McpConnector {
  return {
    connector_id: "rfem",
    display_name: "RFEM 6",
    vendor: "Dlubal",
    runtime_type: "local_http",
    transport: "streamable-http",
    auth_modes: ["local_secret"],
    profiles: ["read_only", "model_editing"],
    display: {
      icon: "rfem",
      category: "structural",
      description: "Dlubal RFEM 6 local MCP connector.",
    },
    status: {
      connector_id: "rfem",
      ready: false,
      running: false,
      auth_required: authRequired,
      status: authRequired ? "stopped" : "ready",
    },
    capability_counts: { tools: 0, resources: 0, prompts: 0 },
    custom_server_supported: false,
  };
}

function mockRfemSecretFetch() {
  let connector = rfemConnector(true);
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";

    if (url.endsWith("/api/mcp/connectors") && method === "GET") {
      return jsonResponse({ catalog_revision: "rfem-revision", items: [connector] });
    }

    if (url.endsWith("/api/mcp/connectors/rfem/secrets") && method === "POST") {
      expect(JSON.parse(String(init?.body))).toEqual({
        key: "dlubal_api_key",
        value: "ak-user",
      });
      connector = rfemConnector(false);
      return jsonResponse({
        configured: true,
        key: "dlubal_api_key",
        masked_value: "****user",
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

  it("renders MCP runtime connectors and capability catalog", async () => {
    const fetchMock = mockConnectorFetch();
    render(<ConnectorsPage />);

    expect(screen.getByRole("heading", { name: "连接器" })).toBeInTheDocument();
    expect(screen.queryByText(/Claude Desktop/)).toBeNull();
    expect(screen.getByText("已安装连接器")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Mock MCP" })).toBeInTheDocument();
    expect(screen.getByText("tools 3")).toBeInTheDocument();
    expect(screen.getByText("resources 1")).toBeInTheDocument();
    expect(screen.getByText("prompts 1")).toBeInTheDocument();
    expect(screen.getByText("Stable test connector")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Mock MCP/ })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(screen.getByRole("heading", { name: "运行与接入" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "能力目录" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "启动" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "停止" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重新发现" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "查看日志" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "查看能力目录" }));

    expect(await screen.findByText("搜索 Mock 目录")).toBeInTheDocument();
    expect(screen.getByText("mock://catalog")).toBeInTheDocument();
    expect(screen.getByText("mock_design_brief")).toBeInTheDocument();
    expect(screen.queryByText(/自定义 MCP URL/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "查看日志" }));
    expect(await screen.findByText(/server line/)).toBeInTheDocument();
    expect(screen.getByText(/runtime line/)).toBeInTheDocument();

    const requestedUrls = fetchMock.mock.calls.map(([input]) => String(input));
    expect(requestedUrls).toEqual(
      expect.arrayContaining([
        expect.stringContaining("/api/mcp/connectors"),
        expect.stringContaining("/api/mcp/connectors/mock/logs?lines=200"),
      ]),
    );
  });

  it("lets users save the RFEM local secret before starting the connector", async () => {
    const fetchMock = mockRfemSecretFetch();
    render(<ConnectorsPage />);

    expect(await screen.findByRole("heading", { name: "RFEM 6" })).toBeInTheDocument();
    expect(screen.getByText("需要认证")).toBeInTheDocument();
    expect(screen.getByText("先保存 Dlubal API key，再启动本地连接器。")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "启动" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Dlubal API key"), {
      target: { value: "ak-user" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存认证" }));

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/mcp/connectors/rfem/secrets",
        expect.objectContaining({
          body: JSON.stringify({ key: "dlubal_api_key", value: "ak-user" }),
          method: "POST",
        }),
      ),
    );
    expect(await screen.findByText("认证已保存，可以启动连接器。")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "启动" })).not.toBeDisabled();
  });
});
