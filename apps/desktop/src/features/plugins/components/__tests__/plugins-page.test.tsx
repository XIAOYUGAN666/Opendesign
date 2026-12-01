import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginsPage } from "@/features/plugins/components/plugins/plugins-page";
import { PluginRuntimeProvider } from "@/features/plugins/components/plugins/plugin-runtime-provider";
import { PluginItem } from "@/features/plugins/components/plugins/plugin-item";
import { browserPluginCatalog } from "@/features/plugins/browser-fixture";
import { createPluginClient } from "@/features/plugins/client";
import { createPluginAgentClient } from "@/features/plugins/agent-client";
import type { PluginOperationV3 } from "@/features/plugins/view-types";
jest.mock("@/features/plugins/agent-client", () => ({
  ...jest.requireActual("@/features/plugins/agent-client"),
  createPluginAgentClient: jest.fn(),
}));

jest.mock("@/features/plugins/client", () => ({
  ...jest.requireActual("@/features/plugins/client"),
  createPluginClient: jest.fn(() =>
    jest.requireActual("@/features/plugins/e2e-client").createPluginClient(),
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

beforeAll(() => {
  if (!globalThis.structuredClone)
    globalThis.structuredClone = (value) => JSON.parse(JSON.stringify(value));
});
const mockPush = jest.fn();
const mockSwitchToThread = jest.fn();
const mockUseThreadLoading = jest.fn();
jest.mock("@/features/chat/components/thread-loading-context", () => ({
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

jest.mock("@/lib/backend/lifecycle/agent-runtime", () => ({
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
    mockSearchParams = new URLSearchParams("view=discover");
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
      .requireActual("@/features/plugins/e2e-client")
      .createPluginClient();
    const plugin = {
      ...browserPluginCatalog[1],
      installationState: "installed" as const,
    };
    jest
      .mocked(createPluginClient)
      .mockReturnValueOnce({ ...actual, list: jest.fn(async () => [plugin]) });
    mockSearchParams = new URLSearchParams("package=rhino");
    renderPage();
    await screen.findByRole("navigation", { name: "breadcrumb" });
    expect(
      screen.queryByRole("button", { name: "更新" }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    expect(
      await screen.findByRole("menuitem", { name: "更新最新版本" }),
    ).toBeVisible();
    expect(screen.getByRole("menuitem", { name: "卸载" })).toBeVisible();
  });

  it("test_market_offline_cache_remains_visible", async () => {
    const actual = jest
      .requireActual("@/features/plugins/e2e-client")
      .createPluginClient();
    jest.mocked(createPluginClient).mockReturnValueOnce({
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
    mockSearchParams = new URLSearchParams();
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Verified cached package/u }),
    ).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "刷新市场" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "暂时无法刷新插件市场。",
    );
    await userEvent.click(screen.getByRole("button", { name: "已安装" }));
    expect(
      screen
        .getByRole("button", { name: /Verified cached package/u })
        .closest('[data-slot="item"]'),
    ).toHaveTextContent("已启用");
  });

  it("shows each package once when the catalog includes uncategorized packages", async () => {
    const client = jest
      .requireActual("@/features/plugins/e2e-client")
      .createPluginClient();
    const [first, second] = browserPluginCatalog;
    jest.mocked(createPluginClient).mockReturnValueOnce({
      ...client,
      list: jest.fn().mockResolvedValue([
        {
          ...first,
          presentation: { ...first.presentation, category: "engineering" },
        },
        { ...second, presentation: { ...second.presentation, category: "" } },
      ]),
    });

    renderPage();
    await screen.findByRole("button", { name: second.displayName });
    expect(
      screen.getAllByRole("button", { name: first.displayName }),
    ).toHaveLength(1);
  });

  it.each([["", "Dlubal RFEM", "Rhino"]])(
    "separates installed management from discovery (%s)",
    async (query, shown, hidden) => {
      mockSearchParams = new URLSearchParams(query);
      const client = jest
        .requireActual("@/features/plugins/e2e-client")
        .createPluginClient();
      const [installed, available] = browserPluginCatalog;
      jest.mocked(createPluginClient).mockReturnValueOnce({
        ...client,
        list: jest
          .fn()
          .mockResolvedValue([
            { ...installed, installationState: "installed" },
            available,
          ]),
      });
      renderPage();
      expect(await screen.findByRole("button", { name: shown })).toBeVisible();
      expect(
        screen.queryByRole("button", { name: hidden }),
      ).not.toBeInTheDocument();
    },
  );

  it.each([
    ["plugin", ["Mixed", "MCP only"], ["Skill package"]],
    ["skill", ["Skill package"], ["Mixed", "MCP only"]],
  ] as const)(
    "shows installed and available %s packages in discovery",
    async (kind, shown, hidden) => {
      const fixture = jest
        .requireActual("@/features/plugins/e2e-client")
        .createPluginClient();
      const template = browserPluginCatalog[0];
      jest.mocked(createPluginClient).mockReturnValueOnce({
        ...fixture,
        list: jest.fn(async () => [
          {
            ...template,
            packageId: "mixed",
            displayName: "Mixed",
            catalogKind: "plugin" as const,
            installationState: "installed" as const,
          },
          {
            ...template,
            packageId: "mcp",
            displayName: "MCP only",
            catalogKind: "plugin" as const,
            installationState: "notInstalled" as const,
          },
          {
            ...template,
            packageId: "skill",
            displayName: "Skill package",
            catalogKind: "skill" as const,
            installationState: "notInstalled" as const,
          },
        ]),
      });
      render(
        <PluginRuntimeProvider>
          <PluginsPage kind={kind} />
        </PluginRuntimeProvider>,
      );
      for (const name of shown)
        expect(await screen.findByRole("button", { name })).toBeVisible();
      for (const name of hidden)
        expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
    },
  );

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
    expect(mockPush).toHaveBeenCalledWith(
      "/plugins?view=discover&package=dlubal-rfem",
      {
        scroll: false,
      },
    );
    expect(screen.queryByText("正在安装")).not.toBeInTheDocument();
  });

  it("opens a direct URL and safely ignores an unknown package", async () => {
    mockSearchParams = new URLSearchParams("package=rhino");
    const view = renderPage();
    expect(await screen.findByRole("heading", { name: "Rhino" })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    view.unmount();
    mockSearchParams = new URLSearchParams("view=discover&package=unknown");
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
    ["installed", "已启用"],
    ["activationPending", "未就绪"],
    ["repairRequired", "未就绪"],
  ] as const)(
    "keeps installation state %s as a plugin preference label %s",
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
      .requireActual("@/features/plugins/e2e-client")
      .createPluginClient();
    const list = jest.fn().mockResolvedValue(browserPluginCatalog);
    const refreshMarketplace = jest.fn().mockResolvedValue([
      {
        ...browserPluginCatalog[0],
        revision: 8,
        displayName: "Fresh verified market",
      },
    ]);
    jest
      .mocked(createPluginClient)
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
      .requireActual("@/features/plugins/e2e-client")
      .createPluginClient();
    let finish!: (views: typeof browserPluginCatalog) => void;
    const refreshMarketplace = jest.fn().mockReturnValue(
      new Promise<typeof browserPluginCatalog>((resolve) => {
        finish = resolve;
      }),
    );
    jest
      .mocked(createPluginClient)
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
