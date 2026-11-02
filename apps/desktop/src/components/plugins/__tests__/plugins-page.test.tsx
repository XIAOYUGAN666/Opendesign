import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginsPage } from "@/components/plugins/plugins/plugins-page";
import { PluginRuntimeProvider } from "@/components/plugins/plugins/plugin-runtime-provider";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import { createPluginHostClient } from "@/lib/plugins/client";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import type { PluginOperationV3 } from "@/lib/plugins/generated/host-contract.v3";
jest.mock("@/lib/plugins/agent-client", () => ({
  ...jest.requireActual("@/lib/plugins/agent-client"),
  createPluginAgentClient: jest.fn(),
}));

jest.mock("@/lib/plugins/client", () => ({
  ...jest.requireActual("@/lib/plugins/client"),
  createPluginHostClient: jest.fn(() =>
    jest.requireActual("@/lib/plugins/client").createPluginHostClient(),
  ),
}));

it("test_plain_standard_manifest_displays_correct_identity", () => {
  render(
    <PluginItem
      plugin={{
        ...browserPluginCatalog[0],
        packageId: "third-party",
        displayName: "Root title",
        description: "Root description",
        pluginVersion: "1.2.3",
        presentation: {
          name: "Wrong client title",
          description: "Wrong client description",
          category: "Engineering Design",
          author: "Root author",
          version: "wrong",
          iconKey: "generic",
        },
      }}
      onSelect={jest.fn()}
    />,
  );
  expect(screen.getByRole("button", { name: "Root title" })).toBeEnabled();
  expect(screen.getByText("Root description")).toBeVisible();
  expect(screen.queryByText(/Engineering Design/u)).not.toBeInTheDocument();
  expect(screen.queryByText(/Root author/u)).not.toBeInTheDocument();
  expect(screen.queryByText(/1.2.3/u)).not.toBeInTheDocument();
  expect(screen.queryByText(/Wrong client/u)).not.toBeInTheDocument();
});

const mockPush = jest.fn();
const mockSwitchToThread = jest.fn();
const mockUseThreadLoading = jest.fn();
jest.mock("@/components/chat/thread-loading-context", () => ({
  useThreadLoading: () => mockUseThreadLoading(),
}));
jest.mock("@assistant-ui/react", () => ({
  useAui: () => ({ threads: () => ({ switchToThread: mockSwitchToThread }) }),
}));
let mockSearchParams = new URLSearchParams();
let mockAgentReady = false;
let mockNativeRuntime = false;
const mockConnection = {
  assistantId: "agent" as const,
  agentServerUrl: "http://127.0.0.1:2024",
  uiAccessToken: "test-access",
};

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: jest.fn() }),
  useSearchParams: () => mockSearchParams,
}));

jest.mock("@/components/MyAssistant", () => ({
  useAgentServerRuntime: () => ({
    state: mockAgentReady
      ? { phase: "ready", connection: mockConnection }
      : { phase: "failed", error: { category: "serverExited" } },
  }),
}));

jest.mock("@tauri-apps/api/core", () => ({
  isTauri: () => mockNativeRuntime,
  invoke: jest.fn(),
}));

jest.mock("@tauri-apps/api/event", () => ({
  listen: jest.fn(async () => () => undefined),
}));

describe("PluginsPage", () => {
  beforeAll(() => {
    if (!window.PointerEvent)
      Object.defineProperty(window, "PointerEvent", {
        configurable: true,
        value: MouseEvent,
      });
  });
  const renderPage = () =>
    render(
      <PluginRuntimeProvider>
        <PluginsPage />
      </PluginRuntimeProvider>,
    );

  beforeEach(() => {
    mockUseThreadLoading.mockReturnValue(null);
    mockPush.mockReset();
    mockSwitchToThread.mockReset();
    mockAgentReady = false;
    mockNativeRuntime = false;
    mockSearchParams = new URLSearchParams();
  });

  it("shows package details as a page with a breadcrumb, not a dialog", async () => {
    mockSearchParams = new URLSearchParams("package=rhino");
    renderPage();
    expect(
      await screen.findByRole("navigation", { name: "breadcrumb" }),
    ).toHaveTextContent("Rhino");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("list", { name: "插件目录" }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "返回插件" }));
    expect(mockPush).toHaveBeenCalledWith("/plugins", { scroll: false });
  });

  it("puts installed package update and uninstall in the overflow menu", async () => {
    mockNativeRuntime = true;
    const actual = jest
      .requireActual("@/lib/plugins/client")
      .createPluginHostClient();
    const plugin = {
      ...browserPluginCatalog[1],
      installationState: "installed" as const,
    };
    jest
      .mocked(createPluginHostClient)
      .mockReturnValueOnce({ ...actual, list: jest.fn(async () => [plugin]) });
    mockSearchParams = new URLSearchParams("package=rhino");
    renderPage();
    await screen.findByRole("navigation", { name: "breadcrumb" });
    expect(
      screen.queryByRole("button", { name: "更新" }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    expect(await screen.findByRole("menuitem", { name: "更新" })).toBeVisible();
    expect(screen.getByRole("menuitem", { name: "卸载" })).toBeVisible();
  });

  it("connects Rhino through the unified connector action", async () => {
    mockNativeRuntime = true;
    const plugin = {
      ...browserPluginCatalog[1],
      installationState: "activationPending" as const,
      enabled: true,
    };
    const connect = jest.fn().mockResolvedValue(plugin);
    const actual = jest
      .requireActual("@/lib/plugins/client")
      .createPluginHostClient();
    jest.mocked(createPluginHostClient).mockReturnValueOnce({
      ...actual,
      list: jest.fn(async () => [plugin]),
      get: jest.fn(async () => plugin),
      connect,
    });
    mockSearchParams = new URLSearchParams("package=rhino");
    renderPage();
    await userEvent.click(
      await screen.findByRole("button", { name: "插件操作" }),
    );
    await userEvent.click(
      await screen.findByRole("menuitem", { name: "重新连接" }),
    );
    await waitFor(() => expect(connect).toHaveBeenCalledTimes(1));
  });

  it("retries the same uninstall after its detail closed before the Host reply", async () => {
    mockNativeRuntime = true;
    let plugin = {
      ...browserPluginCatalog[1],
      installationState: "installed" as const,
      revision: 83,
    };
    let resolve!: (value: PluginOperationV3) => void;
    const reply = new Promise<PluginOperationV3>((done) => {
      resolve = done;
    });
    const uninstall = jest
      .fn()
      .mockReturnValueOnce(reply)
      .mockImplementation(async () => failed);
    const retry = jest.fn(async () => plugin);
    const actual = jest
      .requireActual("@/lib/plugins/client")
      .createPluginHostClient();
    jest.mocked(createPluginHostClient).mockReturnValueOnce({
      ...actual,
      list: jest.fn(async () => [plugin]),
      get: jest.fn(async () => plugin),
      getOperation: jest.fn(async () => failed),
      uninstall,
      retry,
    });
    mockSearchParams = new URLSearchParams(`package=${plugin.packageId}`);
    const view = renderPage();
    await userEvent.click(
      await screen.findByRole("button", { name: "插件操作" }),
    );
    await userEvent.click(
      await screen.findByRole("menuitem", { name: "卸载" }),
    );
    await waitFor(() => expect(uninstall).toHaveBeenCalledTimes(1));
    const original = uninstall.mock.calls[0][0];
    mockSearchParams = new URLSearchParams();
    view.rerender(
      <PluginRuntimeProvider>
        <PluginsPage />
      </PluginRuntimeProvider>,
    );
    const failed: PluginOperationV3 = {
      schemaVersion: 3,
      packageId: plugin.packageId,
      operationId: original.requestId,
      kind: "uninstall",
      state: "failed",
      stage: "removing",
      revision: 3,
      canCancel: false,
      cancelRequested: false,
      startedAtMs: 1,
      updatedAtMs: 2,
      error: "pluginBusy",
    };
    plugin = { ...plugin, revision: 84, operationId: original.requestId };
    resolve(failed);
    mockSearchParams = new URLSearchParams(`package=${plugin.packageId}`);
    view.rerender(
      <PluginRuntimeProvider>
        <PluginsPage />
      </PluginRuntimeProvider>,
    );
    await userEvent.click(
      await screen.findByRole("button", { name: "重试本次卸载" }),
    );
    await waitFor(() => expect(retry).toHaveBeenCalledTimes(1));
    expect(uninstall.mock.calls).toEqual([[original]]);
    expect(retry).toHaveBeenCalledWith({
      packageId: plugin.packageId,
      expectedRevision: 84,
      requestId: expect.any(String),
    });
    expect(original.expectedRevision).toBe(83);
  });

  it.each([false, true])(
    "switches the busy Thread through the optional loading owner before routing (%s)",
    async (withLoading) => {
      const selectThread = jest.fn().mockResolvedValue(undefined);
      if (withLoading) mockUseThreadLoading.mockReturnValue({ selectThread });
      mockAgentReady = true;
      mockNativeRuntime = true;
      const threadId = "00000000-0000-0000-0000-000000000001";
      const plugin = {
        ...browserPluginCatalog[0],
        installationState: "installed" as const,
        enabled: true,
      };
      const actual = jest
        .requireActual("@/lib/plugins/client")
        .createPluginHostClient();
      jest.mocked(createPluginHostClient).mockReturnValueOnce({
        ...actual,
        list: jest.fn().mockResolvedValue([plugin]),
        get: jest.fn().mockResolvedValue(plugin),
        update: jest.fn().mockRejectedValue({ category: "pluginBusy" }),
      });
      jest.mocked(createPluginAgentClient).mockReturnValue({
        tools: jest.fn().mockResolvedValue({
          identity: {
            packageId: plugin.packageId,
            sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins",
          },
          revision: 1,
          schemaVersion: 2,
          toolCatalogDigest: "digest",
          tools: [],
          activeThreadIds: [threadId],
        }),
        preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
      } as unknown as ReturnType<typeof createPluginAgentClient>);
      mockSearchParams = new URLSearchParams(`package=${plugin.packageId}`);
      renderPage();
      await userEvent.click(
        await screen.findByRole("button", { name: "插件操作" }),
      );
      await userEvent.click(
        await screen.findByRole("menuitem", { name: "更新" }),
      );
      await userEvent.click(
        await screen.findByRole("button", { name: "打开正在使用插件的会话 1" }),
      );
      const switchThread = withLoading ? selectThread : mockSwitchToThread;
      await waitFor(() => expect(switchThread).toHaveBeenCalledWith(threadId));
      if (withLoading) expect(mockSwitchToThread).not.toHaveBeenCalled();
      expect(mockPush).toHaveBeenCalledWith("/");
      expect(switchThread.mock.invocationCallOrder[0]).toBeLessThan(
        mockPush.mock.invocationCallOrder[0],
      );
    },
  );

  it("test_market_offline_cache_remains_visible", async () => {
    const actual = jest
      .requireActual("@/lib/plugins/client")
      .createPluginHostClient();
    jest.mocked(createPluginHostClient).mockReturnValueOnce({
      ...actual,
      refreshMarketplace: jest
        .fn()
        .mockRejectedValue({ category: "downloadFailed" }),
      list: jest.fn().mockResolvedValue([
        {
          ...browserPluginCatalog[0],
          displayName: "Verified cached package",
          installationState: "installed",
          enabled: true,
        },
      ]),
    });
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Verified cached package/u }),
    ).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "刷新市场" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "downloadFailed",
    );
    await userEvent.click(screen.getByRole("button", { name: "已安装" }));
    expect(
      screen
        .getByRole("button", { name: /Verified cached package/u })
        .closest('[data-slot="item"]'),
    ).toHaveTextContent("未连接");
  });

  it("shows a two-column catalog without opening a detail by default", async () => {
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Dlubal RFEM/u }),
    ).toBeVisible();
    expect(screen.getByRole("button", { name: /Rhino/u })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("list", { name: "插件目录" })).toHaveClass(
      "md:grid-cols-2",
    );
  });

  it("opens detail from the item", async () => {
    const user = userEvent.setup();
    renderPage();
    const item = await screen.findByRole("button", { name: /Dlubal RFEM/u });
    expect(item.closest('[data-slot="item"]')).not.toHaveTextContent("已连接");
    await user.click(item);
    expect(mockPush).toHaveBeenCalledWith("/plugins?package=dlubal-rfem", {
      scroll: false,
    });
    expect(screen.queryByText("正在安装")).not.toBeInTheDocument();
  });

  it("opens a direct URL and safely ignores an unknown package", async () => {
    mockSearchParams = new URLSearchParams("package=rhino");
    const view = renderPage();
    expect(await screen.findByRole("heading", { name: "Rhino" })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    view.unmount();
    mockSearchParams = new URLSearchParams("package=unknown");
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Dlubal RFEM/u }),
    ).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("preserves unrelated query parameters on close", async () => {
    const user = userEvent.setup();
    mockSearchParams = new URLSearchParams("filter=installed&package=rhino");
    renderPage();
    await user.click(await screen.findByRole("button", { name: "返回插件" }));
    await waitFor(() =>
      expect(mockPush).toHaveBeenCalledWith("/plugins?filter=installed", {
        scroll: false,
      }),
    );
  });

  it.each([
    ["notInstalled", ""],
    ["installed", "未连接"],
    ["activationPending", "未就绪"],
    ["repairRequired", "未就绪"],
  ] as const)(
    "keeps installation state %s separate from software connection status %s",
    (installationState, marker) => {
      const rhino = browserPluginCatalog[1];

      render(
        <PluginItem
          plugin={{ ...rhino, enabled: true, installationState }}
          onSelect={jest.fn()}
        />,
      );
      const item = screen.getByRole("button", { name: /Rhino/u });
      if (marker)
        expect(item.closest('[data-slot="item"]')).toHaveTextContent(marker);
      else
        expect(item.closest('[data-slot="item"]')).not.toHaveTextContent(
          "未连接",
        );
      expect(item.querySelector("button")).toBeNull();
    },
  );
  it("refreshes the official market explicitly without rereading only the local catalog", async () => {
    const actual = jest
      .requireActual("@/lib/plugins/client")
      .createPluginHostClient();
    const list = jest.fn().mockResolvedValue(browserPluginCatalog);
    const refreshMarketplace = jest.fn().mockResolvedValue([
      {
        ...browserPluginCatalog[0],
        revision: 8,
        displayName: "Fresh verified market",
      },
    ]);
    jest
      .mocked(createPluginHostClient)
      .mockReturnValueOnce({ ...actual, list, refreshMarketplace });
    renderPage();
    await screen.findByRole("button", { name: /Dlubal RFEM/u });
    expect(refreshMarketplace).not.toHaveBeenCalled();
    await userEvent.click(
      screen.getByRole("button", { name: /刷新(?:插件|市场)/u }),
    );
    await waitFor(() => expect(refreshMarketplace).toHaveBeenCalledTimes(1));
    expect(list).toHaveBeenCalledTimes(1);
    expect(
      await screen.findByRole("button", { name: /Fresh verified market/u }),
    ).toBeVisible();
  });

  it("disables only the market refresh while its request is pending", async () => {
    const actual = jest
      .requireActual("@/lib/plugins/client")
      .createPluginHostClient();
    let finish!: (views: typeof browserPluginCatalog) => void;
    const refreshMarketplace = jest.fn().mockReturnValue(
      new Promise<typeof browserPluginCatalog>((resolve) => {
        finish = resolve;
      }),
    );
    jest
      .mocked(createPluginHostClient)
      .mockReturnValueOnce({ ...actual, refreshMarketplace });
    renderPage();
    await screen.findByRole("button", { name: /Dlubal RFEM/u });
    const button = screen.getByRole("button", { name: "刷新市场" });
    await userEvent.click(button);
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: /Dlubal RFEM/u })).toBeEnabled();
    finish(browserPluginCatalog);
    await waitFor(() => expect(button).toBeEnabled());
  });
});
