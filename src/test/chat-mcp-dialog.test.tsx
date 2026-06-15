import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  deferred,
  jsonResponse,
  mockAdminFetch,
  streamMocks,
  submitMock,
} from "./chat-harness";
import { ChatLayout } from "../features/chat/ChatLayout";
import type { ThreadMcpSettings } from "../features/connectors/types";

function mockMcpFetch(
  initialSettings: ThreadMcpSettings = {
    catalog_revision: "test-revision",
    thread_id: "thread-1",
    connectors: {},
    updated_at: "",
  },
  threadSettingsResponse?: Promise<Response>,
  capabilitiesResponse?: Promise<Response>,
) {
  const baseFetch = mockAdminFetch();
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";

    if (url.endsWith("/api/mcp/connectors") && method === "GET") {
      return jsonResponse({
        catalog_revision: "test-revision",
        items: [
          {
            connector_id: "mock",
            display_name: "Mock MCP",
            vendor: "OpenDesign",
            runtime_type: "local_http",
            transport: "streamable-http",
            auth_modes: ["none"],
            profiles: ["read_only", "model_editing"],
            display: {},
            status: {
              connector_id: "mock",
              ready: true,
              running: true,
              auth_required: false,
              status: "running",
            },
            capability_counts: { tools: 2, resources: 1, prompts: 1 },
          },
        ],
      });
    }

    if (url.endsWith("/api/mcp/connectors/mock/capabilities") && method === "GET") {
      if (capabilitiesResponse) {
        return capabilitiesResponse;
      }
      return jsonResponse({
        tools: [
          {
            type: "tool",
            connector_id: "mock",
            name: "search_catalog",
            canonical_name: "mcp__mock__search_catalog",
            risk_level: "read",
            requires_confirmation: false,
            enabled_by_default: true,
            display: { title: "搜索 Mock 目录" },
          },
          {
            type: "tool",
            connector_id: "mock",
            name: "create_design_item",
            canonical_name: "mcp__mock__create_design_item",
            risk_level: "high",
            requires_confirmation: true,
            enabled_by_default: false,
            display: { title: "创建 Mock 设计对象" },
          },
        ],
        resources: [{ connector_id: "mock", name: "mock://catalog" }],
        prompts: [{ connector_id: "mock", name: "mock_design_brief" }],
      });
    }

    if (url.includes("/api/threads/") && url.endsWith("/mcp") && method === "GET") {
      if (threadSettingsResponse) {
        return threadSettingsResponse;
      }
      return jsonResponse(initialSettings);
    }

    if (url.includes("/api/threads/") && url.endsWith("/mcp") && method === "PUT") {
      const savedSettings = JSON.parse(String(init?.body ?? "{}")) as {
        catalog_revision?: string;
        connectors: ThreadMcpSettings["connectors"];
      };
      expect(savedSettings.connectors.mock.profile).toBe("read_only");
      return jsonResponse({
        catalog_revision: "test-revision",
        thread_id: "thread-1",
        connectors: savedSettings.connectors,
        updated_at: "now",
      });
    }

    return baseFetch(input, init);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function expectLastSubmitToUseMcpContext(
  content: string,
  expectedContext: {
    enabled_mcp_servers: string[];
    enabled_tool_groups: string[];
  },
) {
  const call = submitMock.mock.calls[submitMock.mock.calls.length - 1];
  expect(call).toBeTruthy();
  const [values, options] = call as [Record<string, unknown>, Record<string, unknown>];

  expect(values).toEqual(expect.objectContaining({
    messages: [{ type: "human", content }],
  }));
  expect(values).not.toHaveProperty("pending_attachments");
  for (const contextOnlyKey of ["mcp", "enabled_mcp_servers", "enabled_tool_groups"]) {
    expect(values).not.toHaveProperty(contextOnlyKey);
  }

  expect(options).toEqual(expect.objectContaining({
    multitaskStrategy: "enqueue",
    context: expect.objectContaining({
      user_id: "local-user",
      organization_id: "local-organization",
      workspace_id: "local-workspace",
      project_id: "local-project",
      web_search_enabled: false,
      dlubal_knowledge_enabled: false,
      ...expectedContext,
    }),
  }));
}

async function saveMockConnector(fetchMock: ReturnType<typeof mockMcpFetch>) {
  fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
  const dialog = await screen.findByRole("dialog", { name: "当前会话连接器" });

  fireEvent.click(within(dialog).getByRole("checkbox", { name: /Mock MCP/ }));
  expect(await within(dialog).findByRole("checkbox", { name: /搜索 Mock 目录/ })).toBeChecked();
  expect(within(dialog).getByRole("checkbox", { name: /创建 Mock 设计对象/ })).not.toBeChecked();
  fireEvent.click(within(dialog).getByRole("button", { name: "保存" }));

  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/api/threads/thread-1/mcp",
      expect.objectContaining({
        method: "PUT",
        body: JSON.stringify({
          catalog_revision: "test-revision",
          connectors: {
            mock: {
              enabled: true,
              profile: "read_only",
              enabled_tools: ["mcp__mock__search_catalog"],
              disabled_tools: ["mcp__mock__create_design_item"],
            },
          },
        }),
      }),
    );
  });
  await waitFor(() => {
    expect(screen.queryByRole("dialog", { name: "当前会话连接器" })).toBeNull();
  });
}

describe("Chat MCP dialog", () => {
  beforeEach(() => {
    streamMocks.stream.threadId = "thread-1";
    window.localStorage.setItem("opendesign.langgraph.thread_id", "thread-1");
    submitMock.mockResolvedValue(undefined);
  });

  it("saves connector and tool settings for the current thread", async () => {
    const fetchMock = mockMcpFetch();
    render(<ChatLayout />);

    await saveMockConnector(fetchMock);
  });

  it("submits the saved MCP snapshot through official stream context", async () => {
    const fetchMock = mockMcpFetch();
    render(<ChatLayout />);

    await saveMockConnector(fetchMock);
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "使用 Mock MCP 搜索目录" },
    });
    await waitFor(() => expect(screen.getByTestId("conversation-send")).not.toBeDisabled());
    fireEvent.submit(screen.getByTestId("composer-shell"));

    await waitFor(() => {
      expectLastSubmitToUseMcpContext("使用 Mock MCP 搜索目录", {
        enabled_mcp_servers: ["mock"],
        enabled_tool_groups: ["mcp__mock__search_catalog"],
      });
    });
  });

  it("waits for thread MCP settings before submitting", async () => {
    const delayedSettings = deferred<Response>();
    mockMcpFetch(undefined, delayedSettings.promise);
    render(<ChatLayout />);

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "使用已保存的 MCP 设置" },
    });
    await waitFor(() => {
      expect(screen.getByTestId("conversation-send")).toHaveAttribute(
        "aria-label",
        "连接器设置加载中",
      );
    });
    fireEvent.submit(screen.getByTestId("composer-shell"));
    expect(submitMock).not.toHaveBeenCalled();

    await act(async () => {
      delayedSettings.resolve(
        jsonResponse({
          catalog_revision: "loaded-revision",
          thread_id: "thread-1",
          connectors: {
            mock: {
              enabled: true,
              profile: "read_only",
              enabled_tools: ["mcp__mock__search_catalog"],
              disabled_tools: ["mcp__mock__create_design_item"],
            },
          },
          updated_at: "loaded",
        }),
      );
      await delayedSettings.promise;
    });

    await waitFor(() => expect(screen.getByTestId("conversation-send")).not.toBeDisabled());
    fireEvent.submit(screen.getByTestId("composer-shell"));

    await waitFor(() => {
      expectLastSubmitToUseMcpContext("使用已保存的 MCP 设置", {
        enabled_mcp_servers: ["mock"],
        enabled_tool_groups: ["mcp__mock__search_catalog"],
      });
    });
  });

  it("loads capabilities for previously enabled connectors", async () => {
    const fetchMock = mockMcpFetch({
      catalog_revision: "test-revision",
      thread_id: "thread-1",
      connectors: {
        mock: {
          enabled: true,
          profile: "read_only",
          enabled_tools: ["mcp__mock__search_catalog"],
          disabled_tools: ["mcp__mock__create_design_item"],
        },
      },
      updated_at: "previous",
    });
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
    const dialog = await screen.findByRole("dialog", { name: "当前会话连接器" });

    expect(await within(dialog).findByRole("checkbox", { name: /搜索 Mock 目录/ })).toBeChecked();
    expect(within(dialog).getByRole("checkbox", { name: /创建 Mock 设计对象/ })).not.toBeChecked();
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/api/mcp/connectors/mock/capabilities",
      expect.any(Object),
    );
  });

  it("closes the dialog with Escape", async () => {
    mockMcpFetch();
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
    await screen.findByRole("dialog", { name: "当前会话连接器" });
    fireEvent.keyDown(document, { key: "Escape" });

    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "当前会话连接器" })).toBeNull();
    });
  });

  it("does not save connector settings while capabilities are loading", async () => {
    const delayedCatalog = deferred<Response>();
    const fetchMock = mockMcpFetch(undefined, undefined, delayedCatalog.promise);
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
    const dialog = await screen.findByRole("dialog", { name: "当前会话连接器" });
    fireEvent.click(within(dialog).getByRole("checkbox", { name: /Mock MCP/ }));

    await waitFor(() => {
      expect(within(dialog).getByRole("button", { name: "保存" })).toBeDisabled();
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "保存" }));
    expect(
      fetchMock.mock.calls.some(
        ([url, init]) =>
          String(url).includes("/api/threads/") &&
          String(url).endsWith("/mcp") &&
          init?.method === "PUT",
      ),
    ).toBe(false);

    await act(async () => {
      delayedCatalog.resolve(
        jsonResponse({
          tools: [
            {
              type: "tool",
              connector_id: "mock",
              name: "search_catalog",
              canonical_name: "mcp__mock__search_catalog",
              risk_level: "read",
              enabled_by_default: true,
              display: { title: "搜索 Mock 目录" },
            },
          ],
          resources: [],
          prompts: [],
        }),
      );
      await delayedCatalog.promise;
    });

    expect(await within(dialog).findByRole("checkbox", { name: /搜索 Mock 目录/ })).toBeChecked();
    await waitFor(() => {
      expect(within(dialog).getByRole("button", { name: "保存" })).not.toBeDisabled();
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "保存" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-1/mcp",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            catalog_revision: "test-revision",
            connectors: {
              mock: {
                enabled: true,
                profile: "read_only",
                enabled_tools: ["mcp__mock__search_catalog"],
                disabled_tools: [],
              },
            },
          }),
        }),
      );
    });
  });

  it("does not let delayed thread settings overwrite local edits", async () => {
    const delayedSettings = deferred<Response>();
    const fetchMock = mockMcpFetch(undefined, delayedSettings.promise);
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
    const dialog = await screen.findByRole("dialog", { name: "当前会话连接器" });
    fireEvent.click(within(dialog).getByRole("checkbox", { name: /Mock MCP/ }));

    expect(await within(dialog).findByRole("checkbox", { name: /搜索 Mock 目录/ })).toBeChecked();

    await act(async () => {
      delayedSettings.resolve(
        jsonResponse({
          catalog_revision: "test-revision",
          thread_id: "thread-1",
          connectors: {},
          updated_at: "stale",
        }),
      );
      await delayedSettings.promise;
    });

    await waitFor(() => {
      expect(within(dialog).getByRole("checkbox", { name: /Mock MCP/ })).toBeChecked();
    });

    fireEvent.click(within(dialog).getByRole("button", { name: "保存" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-1/mcp",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            catalog_revision: "test-revision",
            connectors: {
              mock: {
                enabled: true,
                profile: "read_only",
                enabled_tools: ["mcp__mock__search_catalog"],
                disabled_tools: ["mcp__mock__create_design_item"],
              },
            },
          }),
        }),
      );
    });
  });

  it("submits enabled connectors even when every tool is disabled", async () => {
    const fetchMock = mockMcpFetch();
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
    const dialog = await screen.findByRole("dialog", { name: "当前会话连接器" });
    fireEvent.click(within(dialog).getByRole("checkbox", { name: /Mock MCP/ }));
    const defaultTool = await within(dialog).findByRole("checkbox", { name: /搜索 Mock 目录/ });
    fireEvent.click(defaultTool);
    fireEvent.click(within(dialog).getByRole("button", { name: "保存" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/threads/thread-1/mcp",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            catalog_revision: "test-revision",
            connectors: {
              mock: {
                enabled: true,
                profile: "read_only",
                enabled_tools: [],
                disabled_tools: [
                  "mcp__mock__create_design_item",
                  "mcp__mock__search_catalog",
                ],
              },
            },
          }),
        }),
      );
    });
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "当前会话连接器" })).toBeNull();
    });

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "只使用连接器资源" },
    });
    await waitFor(() => expect(screen.getByTestId("conversation-send")).not.toBeDisabled());
    fireEvent.submit(screen.getByTestId("composer-shell"));

    await waitFor(() => {
      expectLastSubmitToUseMcpContext("只使用连接器资源", {
        enabled_mcp_servers: ["mock"],
        enabled_tool_groups: [],
      });
    });
  });
});
